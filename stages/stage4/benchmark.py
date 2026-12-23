#!/usr/bin/env python3
"""Stage 4 lowering benchmark entry point (not implemented yet).

Native execution is preferred. If target hardware is unavailable, write an
explicit fallback report with fallback=true, non-empty static_metrics, and
null runtime speedups.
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
        "[Stage 4] BLOCKED: stages/stage4/benchmark.py is still a placeholder. "
        "Implement native measurement or an honest fallback report first; "
        "no report was generated.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
