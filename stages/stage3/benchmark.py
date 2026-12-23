#!/usr/bin/env python3
"""Stage 3 fused vs unfused benchmark entry point (not implemented yet).

Replace this placeholder with a real benchmark that executes the optimized
graph and writes a schema-valid report to --output. Do not produce runtime
speedups unless they were actually measured.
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
    parser.add_argument("--min-speedup", type=float, default=1.05)
    parser.parse_args()

    print(
        "[Stage 3] BLOCKED: stages/stage3/benchmark.py is still a placeholder. "
        "Implement the real fused/unfused benchmark before unlocking Stage 4; "
        "no performance data was generated.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
