#!/usr/bin/env python3
"""Correctness tests for the ctypes binding.

Run after building the shared library:

    python3 tests/test_bindings.py --suite reference
    python3 tests/test_bindings.py --suite stage1
"""

from __future__ import annotations

import argparse
import array
import math
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "bindings"))

import ai_compiler_lab as acl  # noqa: E402


def make_data(count: int, bias: float) -> list[float]:
    values: list[float] = []
    for i in range(count):
        raw = (i * 13 + 5) % 29 - 14
        values.append((raw + bias) * 0.0625)
    return values


def gemm_oracle(
    a: list[float], b: list[float], m: int, n: int, k: int
) -> list[float]:
    out: list[float] = []
    for i in range(m):
        for j in range(n):
            acc = 0.0
            for p in range(k):
                acc += a[i * k + p] * b[p * n + j]
            out.append(acc)
    return out


class GemmAssertions(unittest.TestCase):
    def assert_gemm_close(
        self,
        got: array.array,
        want: list[float],
        label: str,
    ) -> None:
        self.assertEqual(len(got), len(want), f"{label}: output length mismatch")
        for index, (actual, expected) in enumerate(zip(got, want)):
            tolerance = 1.0e-4 + 1.0e-5 * abs(expected)
            self.assertTrue(
                math.isfinite(actual),
                f"{label}: non-finite value at index {index}",
            )
            self.assertLessEqual(
                abs(actual - expected),
                tolerance,
                f"{label}: mismatch at index {index}: "
                f"got={actual}, want={expected}",
            )

    def check_gemm(self, fn, name: str) -> None:
        shapes = [
            (1, 1, 1),
            (4, 3, 5),
            (7, 11, 13),
            (17, 23, 19),
            (33, 65, 21),
        ]
        for m, n, k in shapes:
            with self.subTest(kernel=name, shape=(m, n, k)):
                a = make_data(m * k, 0.25)
                b = make_data(k * n, -0.5)
                out = array.array("f", [-9999.0]) * (m * n)
                result = fn(a, b, m, n, k, out=out)
                self.assertIs(result, out)
                self.assert_gemm_close(
                    result,
                    gemm_oracle(a, b, m, n, k),
                    f"{name}({m}x{n}x{k})",
                )

        with self.subTest(kernel=name, edge="zero dimensions"):
            self.assertEqual(len(fn([], [], 0, 5, 3)), 0)
            self.assertEqual(len(fn([], [], 5, 0, 3)), 0)
            zeros = fn([], [], 3, 4, 0)
            self.assertEqual(list(zeros), [0.0] * 12)


class ReferenceBindingTests(GemmAssertions):
    def test_gemm_naive(self) -> None:
        self.check_gemm(acl.gemm_naive, "gemm_naive")

    def test_relu(self) -> None:
        values = [-2.0, -0.5, 0.0, 0.75, 3.5]
        result = acl.relu(values)
        self.assertEqual(list(result), [0.0, 0.0, 0.0, 0.75, 3.5])

        in_place = array.array("f", values)
        self.assertIs(acl.relu(in_place, out=in_place), in_place)
        self.assertEqual(list(in_place), [0.0, 0.0, 0.0, 0.75, 3.5])
        self.assertEqual(len(acl.relu([])), 0)

    def test_softmax_rows(self) -> None:
        rows, cols = 3, 4
        values = [
            1000.0, 1001.0, 999.0, 1000.0,
            -3.0, -3.0, -3.0, -3.0,
            -1000.0, 1000.0, 0.0, 500.0,
        ]
        result = acl.softmax_rows(values, rows, cols)
        self.assertEqual(len(result), rows * cols)

        for row in range(rows):
            row_values = values[row * cols : (row + 1) * cols]
            max_value = max(row_values)
            exps = [math.exp(value - max_value) for value in row_values]
            total = sum(exps)
            row_sum = 0.0
            for col in range(cols):
                got = result[row * cols + col]
                want = exps[col] / total
                self.assertTrue(math.isfinite(got))
                self.assertGreaterEqual(got, 0.0)
                self.assertLessEqual(abs(got - want), 1.0e-6)
                row_sum += got
            self.assertLessEqual(abs(row_sum - 1.0), 1.0e-5)

        self.assertAlmostEqual(
            acl.softmax_rows([42.0], 1, 1)[0], 1.0, delta=1.0e-6
        )
        self.assertEqual(len(acl.softmax_rows([], 0, 4)), 0)
        self.assertEqual(len(acl.softmax_rows([], 4, 0)), 0)

    def test_invalid_dimensions_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            acl.gemm_naive([], [], -1, 1, 1)
        with self.assertRaises(ValueError):
            acl.gemm_naive([1.0, 2.0], [1.0], 2, 1, 2)
        with self.assertRaises(ValueError):
            acl.softmax_rows([1.0, 2.0], 2, 2)


class Stage1BindingTests(GemmAssertions):
    def test_gemm_tiled(self) -> None:
        self.check_gemm(acl.gemm_tiled, "gemm_tiled")

    def test_gemm_tiled_rejects_invalid_dimensions(self) -> None:
        with self.assertRaises(ValueError):
            acl.gemm_tiled([], [], -1, 1, 1)
        with self.assertRaises(ValueError):
            acl.gemm_tiled([1.0], [], 1, 1, 2)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--suite",
        choices=("reference", "stage1", "all"),
        default="all",
        help="Test suite to run",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose unittest output",
    )
    args = parser.parse_args()

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    if args.suite in ("reference", "all"):
        suite.addTests(loader.loadTestsFromTestCase(ReferenceBindingTests))
    if args.suite in ("stage1", "all"):
        suite.addTests(loader.loadTestsFromTestCase(Stage1BindingTests))

    print(f"Running Python binding suite: {args.suite}")
    runner = unittest.TextTestRunner(
        verbosity=2 if args.verbose else 1,
    )
    result = runner.run(suite)
    if result.wasSuccessful():
        print("PASS: Python binding checks succeeded")
        return 0
    print(
        f"FAILED: {len(result.failures)} failure(s), "
        f"{len(result.errors)} error(s)",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
