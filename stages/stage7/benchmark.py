#!/usr/bin/env python3
"""Stage 7 FP32/INT8 benchmark entry point (not implemented yet).

Native measurements are preferred. If a required framework or target is
missing, emit an honest fallback report and clearly separate measured host
latency from any static or unavailable target metrics.
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quick", action="store_true")
    mode.add_argument("--full", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--output", help="Benchmark report output path")
    parser.add_argument("--min-speedup", type=float, default=1.0)
    parser.parse_args()

    print(
        "[Stage 7] BLOCKED: stages/stage7/benchmark.py is still a placeholder. "
        "Implement the real FP32/INT8 benchmark or an explicit fallback "
        "report first; no report was generated.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
