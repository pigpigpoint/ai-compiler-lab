#!/usr/bin/env python3
"""Stage 8 final benchmark entry point (not implemented yet).

Replace this placeholder with the reproducible end-to-end benchmark used for
the v1.0 report. This stage requires native measurement and may not use
fallback mode.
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
        "[Stage 8] BLOCKED: stages/stage8/benchmark.py is still a placeholder. "
        "Implement the real end-to-end native benchmark first; "
        "no report was generated.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
