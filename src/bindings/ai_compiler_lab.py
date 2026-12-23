"""CEF-free ctypes binding for the ai-compiler-lab C ABI.

The binding deliberately uses only the Python standard library so Stage 1 can
run on a minimal machine. The C++ shared library is built by CMake.
"""

from __future__ import annotations

import array
import ctypes
import os
from pathlib import Path
from typing import Iterable, Optional, Sequence


ACL_STATUS_OK = 0
ACL_STATUS_INVALID_ARGUMENT = 1
ACL_STATUS_NOT_IMPLEMENTED = 2


class AclError(RuntimeError):
    """Raised when the C ABI returns a non-OK status."""


def _library_candidates() -> list[Path]:
    root = Path(__file__).resolve().parents[2]
    return [
        root / "build" / "libai_compiler_lab.so",
        root / "build" / "libai_compiler_lab.dylib",
        root / "build" / "Release" / "ai_compiler_lab.dll",
        root / "build" / "Debug" / "ai_compiler_lab.dll",
    ]


def _load_library() -> ctypes.CDLL:
    configured = os.environ.get("ACL_LIBRARY_PATH")
    candidates = [Path(configured)] if configured else _library_candidates()
    for candidate in candidates:
        if candidate.is_file():
            return ctypes.CDLL(str(candidate))
    searched = ", ".join(str(path) for path in candidates)
    raise RuntimeError(
        "ai_compiler_lab shared library not found. "
        "Run `cmake -S . -B build -DCMAKE_BUILD_TYPE=Release` and "
        "`cmake --build build -j` first, or set ACL_LIBRARY_PATH. "
        f"Searched: {searched}"
    )


_lib = _load_library()

_lib.acl_gemm_naive.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.c_size_t,
    ctypes.c_size_t,
]
_lib.acl_gemm_naive.restype = ctypes.c_int

_lib.acl_gemm_tiled.argtypes = list(_lib.acl_gemm_naive.argtypes)
_lib.acl_gemm_tiled.restype = ctypes.c_int

_lib.acl_relu.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t]
_lib.acl_relu.restype = ctypes.c_int

_lib.acl_softmax_rows.argtypes = [
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_size_t,
    ctypes.c_size_t,
]
_lib.acl_softmax_rows.restype = ctypes.c_int

_lib.acl_status_string.argtypes = [ctypes.c_int]
_lib.acl_status_string.restype = ctypes.c_char_p


def _status_text(status: int) -> str:
    raw = _lib.acl_status_string(status)
    return raw.decode("utf-8") if raw else f"UNKNOWN_STATUS_{status}"


def _raise_for_status(status: int) -> None:
    if status != ACL_STATUS_OK:
        raise AclError(f"{_status_text(status)} (code={status})")


def _as_f32(values: Iterable[float], name: str) -> array.array:
    if isinstance(values, array.array):
        if values.typecode == "f":
            return values
        return array.array("f", values)
    try:
        return array.array("f", values)
    except (TypeError, OverflowError) as exc:
        raise TypeError(f"{name} must be a sequence of float values") from exc


def _allocate_or_check_out(
    out: Optional[Sequence[float]], size: int, name: str = "out"
) -> array.array:
    if out is None:
        return array.array("f", [0.0]) * size
    if not isinstance(out, array.array) or out.typecode != "f":
        raise TypeError(f"{name} must be an array('f') buffer")
    if len(out) != size:
        raise ValueError(f"{name} must have length {size}, got {len(out)}")
    return out


def _ptr(buf: array.array) -> ctypes.c_void_p:
    return ctypes.c_void_p(buf.buffer_info()[0])


def _validate_gemm(
    a: Sequence[float],
    b: Sequence[float],
    m: int,
    n: int,
    k: int,
    out: Optional[Sequence[float]],
) -> tuple[int, int, int]:
    m_int, n_int, k_int = int(m), int(n), int(k)
    if m_int < 0 or n_int < 0 or k_int < 0:
        raise ValueError("m, n, k must be non-negative")
    if len(a) != m_int * k_int:
        raise ValueError(
            f"a must have length m*k={m_int * k_int}, got {len(a)}"
        )
    if len(b) != k_int * n_int:
        raise ValueError(
            f"b must have length k*n={k_int * n_int}, got {len(b)}"
        )
    if out is not None and len(out) != m_int * n_int:
        raise ValueError(
            f"out must have length m*n={m_int * n_int}, got {len(out)}"
        )
    return m_int, n_int, k_int


def _run_gemm(
    fn: ctypes._CFuncPtr,
    a: Sequence[float],
    b: Sequence[float],
    m: int,
    n: int,
    k: int,
    out: Optional[Sequence[float]] = None,
) -> array.array:
    m_int, n_int, k_int = int(m), int(n), int(k)
    if m_int < 0 or n_int < 0 or k_int < 0:
        raise ValueError("m, n, k must be non-negative")
    # Match the C ABI no-op semantics: when either output dimension is zero,
    # no output is produced and A/B are not read. Validate only `out` size.
    if m_int == 0 or n_int == 0:
        return _allocate_or_check_out(out, 0)
    m_int, n_int, k_int = _validate_gemm(a, b, m, n, k, out)
    a_arr = _as_f32(a, "a")
    b_arr = _as_f32(b, "b")
    c_arr = _allocate_or_check_out(out, m_int * n_int)
    status = fn(
        _ptr(a_arr),
        _ptr(b_arr),
        _ptr(c_arr),
        m_int,
        n_int,
        k_int,
    )
    _raise_for_status(status)
    return c_arr


def gemm_naive(
    a: Sequence[float],
    b: Sequence[float],
    m: int,
    n: int,
    k: int,
    *,
    out: Optional[Sequence[float]] = None,
) -> array.array:
    """Row-major C[m, n] = A[m, k] * B[k, n] using the reference kernel."""

    return _run_gemm(_lib.acl_gemm_naive, a, b, m, n, k, out)


def gemm_tiled(
    a: Sequence[float],
    b: Sequence[float],
    m: int,
    n: int,
    k: int,
    *,
    out: Optional[Sequence[float]] = None,
) -> array.array:
    """Stage 1 TODO: expose acl_gemm_tiled through the same helper."""

    raise NotImplementedError(
        "Stage 1 TODO: implement gemm_tiled by calling "
        "_run_gemm(_lib.acl_gemm_tiled, a, b, m, n, k, out)."
    )


def relu(
    x: Sequence[float],
    *,
    out: Optional[Sequence[float]] = None,
) -> array.array:
    x_arr = _as_f32(x, "x")
    y_arr = _allocate_or_check_out(out, len(x_arr))
    if len(x_arr) == 0:
        return y_arr
    status = _lib.acl_relu(_ptr(x_arr), _ptr(y_arr), len(x_arr))
    _raise_for_status(status)
    return y_arr


def softmax_rows(
    x: Sequence[float],
    rows: int,
    cols: int,
    *,
    out: Optional[Sequence[float]] = None,
) -> array.array:
    rows_int, cols_int = int(rows), int(cols)
    if rows_int < 0 or cols_int < 0:
        raise ValueError("rows and cols must be non-negative")
    x_arr = _as_f32(x, "x")
    if len(x_arr) != rows_int * cols_int:
        raise ValueError(
            f"x must have length rows*cols={rows_int * cols_int}, "
            f"got {len(x_arr)}"
        )
    y_arr = _allocate_or_check_out(out, rows_int * cols_int)
    if rows_int == 0 or cols_int == 0:
        return y_arr
    status = _lib.acl_softmax_rows(
        _ptr(x_arr), _ptr(y_arr), rows_int, cols_int
    )
    _raise_for_status(status)
    return y_arr


__all__ = [
    "ACL_STATUS_OK",
    "ACL_STATUS_INVALID_ARGUMENT",
    "ACL_STATUS_NOT_IMPLEMENTED",
    "AclError",
    "gemm_naive",
    "gemm_tiled",
    "relu",
    "softmax_rows",
]
