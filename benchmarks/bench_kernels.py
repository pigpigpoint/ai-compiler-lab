#!/usr/bin/env python3
"""Run the native C++ GEMM benchmark and emit a reproducible JSON report.

The C++ helper is single-threaded and measures the real GEMM kernels. This
wrapper adds host/build metadata and applies the Stage 1 speedup threshold.
No GPU, RVV, or SVE2 numbers are inferred or fabricated.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import os
import platform
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BINARY = ROOT / "build" / "acl_bench_kernels"
PACKAGE_NAMES = ("numpy", "torch", "triton", "onnx", "onnxruntime")


def package_versions() -> dict[str, str | None]:
    versions: dict[str, str | None] = {}
    for name in PACKAGE_NAMES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    return versions


def cpu_model() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        try:
            for line in cpuinfo.read_text(encoding="utf-8").splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine() or "unknown"


def cmake_cache_value(key: str) -> str | None:
    cache = ROOT / "build" / "CMakeCache.txt"
    if not cache.is_file():
        return None
    prefix = f"{key}:"
    try:
        for line in cache.read_text(encoding="utf-8").splitlines():
            if line.startswith(prefix) and "=" in line:
                return line.split("=", 1)[1].strip()
    except OSError:
        return None
    return None


def compiler_version() -> str:
    configured = cmake_cache_value("CMAKE_CXX_COMPILER")
    candidates = [configured] if configured else []
    candidates.extend(["g++", "c++", "clang++"])
    for candidate in candidates:
        if not candidate:
            continue
        executable = shutil.which(candidate) or candidate
        if not Path(executable).exists():
            continue
        try:
            completed = subprocess.run(
                [executable, "--version"],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if completed.returncode == 0 and completed.stdout.strip():
            return completed.stdout.strip().splitlines()[0]
    return "unknown"


def collect_environment() -> dict[str, Any]:
    logical_cpus = os.cpu_count()
    return {
        "hostname": socket.gethostname(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_model": cpu_model(),
        "logical_cpus": logical_cpus,
        "kernel_threads": 1,
        "build_type": cmake_cache_value("CMAKE_BUILD_TYPE") or "unknown",
        "compiler": compiler_version(),
        "python_version": platform.python_version(),
        "packages": package_versions(),
    }


def failed_report(
    stage: int,
    message: str,
    mode: str,
    min_speedup: float,
    environment: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": 1,
        "stage": stage,
        "status": "failed",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "measurement_mode": "unknown",
        "environment": environment,
        "thresholds": {"min_speedup": min_speedup},
        "correctness": {"all_passed": False},
        "shapes": [],
        "comparison": {
            "baseline": "gemm_naive",
            "candidate": "gemm_tiled",
            "best_speedup": None,
            "geomean_speedup": None,
            "min_speedup_required": min_speedup,
            "threshold_passed": False,
        },
        "error": message,
    }


def resolve_binary() -> Path:
    configured = os.environ.get("ACL_BENCH_BINARY")
    candidates = [Path(configured)] if configured else []
    candidates.extend(
        [
            DEFAULT_BINARY,
            ROOT / "build" / "Release" / "acl_bench_kernels",
            ROOT / "build" / "Debug" / "acl_bench_kernels",
        ]
    )
    for candidate in candidates:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    searched = ", ".join(str(path) for path in candidates)
    raise RuntimeError(
        "acl_bench_kernels not found. Build first with "
        "`cmake -S . -B build -DCMAKE_BUILD_TYPE=Release` and "
        "`cmake --build build -j`. "
        f"Searched: {searched}"
    )


def run_native_benchmark(
    binary: Path, mode: str
) -> tuple[int, dict[str, Any], str]:
    command = [str(binary), "--quick" if mode == "quick" else "--full"]
    completed = subprocess.run(
        command,
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=300,
    )
    stderr = completed.stderr.strip()
    try:
        raw = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Benchmark helper returned invalid JSON: "
            f"{exc}. stderr: {stderr or '<empty>'}"
        ) from exc
    if not isinstance(raw, dict):
        raise RuntimeError("Benchmark helper JSON must be an object")
    return completed.returncode, raw, stderr


def normalize_report(
    raw: dict[str, Any],
    exit_code: int,
    mode: str,
    min_speedup: float,
    environment: dict[str, Any],
) -> dict[str, Any]:
    shapes_raw = raw.get("shapes")
    if not isinstance(shapes_raw, list):
        raise RuntimeError("Benchmark helper JSON is missing a shapes list")

    shapes: list[dict[str, Any]] = []
    speedups: list[float] = []
    all_correct = bool(raw.get("all_correct", False))
    for item in shapes_raw:
        if not isinstance(item, dict):
            raise RuntimeError("Each benchmark shape must be an object")
        implementations = item.get("implementations")
        if not isinstance(implementations, dict):
            raise RuntimeError("A benchmark shape is missing implementations")
        naive = implementations.get("gemm_naive")
        tiled = implementations.get("gemm_tiled")
        if not isinstance(naive, dict) or not isinstance(tiled, dict):
            raise RuntimeError(
                "Each shape must contain gemm_naive and gemm_tiled results"
            )

        naive_ok = naive.get("status") == "ok" and naive.get("correct") is True
        tiled_ok = tiled.get("status") == "ok" and tiled.get("correct") is True
        all_correct = all_correct and naive_ok and tiled_ok

        speedup: float | None = None
        try:
            naive_ms = float(naive.get("best_ms", 0.0))
            tiled_ms = float(tiled.get("best_ms", 0.0))
        except (TypeError, ValueError):
            naive_ms = 0.0
            tiled_ms = 0.0
        if naive_ok and tiled_ok and naive_ms > 0.0 and tiled_ms > 0.0:
            speedup = naive_ms / tiled_ms
            speedups.append(speedup)

        shapes.append(
            {
                **item,
                "speedup_tiled_over_naive": speedup,
            }
        )

    best_speedup: float | None = None
    geomean_speedup: float | None = None
    if speedups:
        best_speedup = max(speedups)
        geomean_speedup = math.exp(
            sum(math.log(value) for value in speedups) / len(speedups)
        )

    threshold_passed = (
        all_correct
        and exit_code == 0
        and best_speedup is not None
        and best_speedup >= min_speedup
        and geomean_speedup is not None
        and geomean_speedup >= 1.0
    )
    report_status = "passed" if threshold_passed else "failed"

    error: str | None = None
    if exit_code != 0:
        error = f"kernel benchmark helper exited with code {exit_code}"
    elif not all_correct:
        error = "one or more kernels failed correctness validation"
    elif not threshold_passed:
        error = (
            "performance threshold not met: "
            f"best_speedup={best_speedup}, "
            f"geomean_speedup={geomean_speedup}, "
            f"required_best_speedup>={min_speedup}"
        )

    return {
        "schema_version": 1,
        "stage": 1,
        "status": report_status,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "mode": mode,
        "measurement_mode": raw.get("measurement_mode", "unknown"),
        "environment": environment,
        "thresholds": {
            "min_speedup": min_speedup,
            "geomean_speedup_min": 1.0,
        },
        "correctness": {
            "all_passed": all_correct,
            "abs_tolerance": 1.0e-3,
            "rel_tolerance": 1.0e-4,
        },
        "shapes": shapes,
        "comparison": {
            "baseline": "gemm_naive",
            "candidate": "gemm_tiled",
            "best_speedup": best_speedup,
            "geomean_speedup": geomean_speedup,
            "min_speedup_required": min_speedup,
            "threshold_passed": threshold_passed,
        },
        "error": error,
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    temporary.replace(path)


def print_summary(report: dict[str, Any]) -> None:
    print(
        f"Stage 1 GEMM benchmark: status={report['status']}, "
        f"mode={report.get('mode', 'unknown')}, "
        f"measurement={report.get('measurement_mode', 'unknown')}"
    )
    comparison = report.get("comparison", {})
    best = comparison.get("best_speedup")
    geomean = comparison.get("geomean_speedup")
    if best is not None:
        print(
            f"  tiled vs naive: best_speedup={best:.3f}x, "
            f"geomean_speedup={geomean:.3f}x, "
            f"required={comparison.get('min_speedup_required')}x"
        )
    else:
        print("  tiled vs naive: no valid speedup (see error)")
    for shape in report.get("shapes", []):
        naive = shape.get("implementations", {}).get("gemm_naive", {})
        tiled = shape.get("implementations", {}).get("gemm_tiled", {})
        print(
            f"  {shape.get('name', '?')}: "
            f"naive={naive.get('gflops', 0.0):.2f} GFLOPS "
            f"({naive.get('status', '?')}), "
            f"tiled={tiled.get('gflops', 0.0):.2f} GFLOPS "
            f"({tiled.get('status', '?')}), "
            f"speedup={shape.get('speedup_tiled_over_naive')}"
        )
    if report.get("error"):
        print(f"  error: {report['error']}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--quick", action="store_true", help="Quick shape set")
    mode_group.add_argument("--full", action="store_true", help="Extended shape set")
    parser.add_argument(
        "--min-speedup",
        type=float,
        default=1.10,
        help="Required best tiled/naive speedup (default: 1.10)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write the JSON report to this path",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress the human-readable summary",
    )
    args = parser.parse_args()

    mode = "full" if args.full else "quick"
    environment = collect_environment()

    try:
        binary = resolve_binary()
        exit_code, raw, _stderr = run_native_benchmark(binary, mode)
        report = normalize_report(
            raw,
            exit_code,
            mode,
            args.min_speedup,
            environment,
        )
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        report = failed_report(1, str(exc), mode, args.min_speedup, environment)

    if args.output:
        write_json(args.output, report)

    if not args.quiet:
        print_summary(report)
        if args.output:
            print(f"Report written to {args.output}")

    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
