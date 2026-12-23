#!/usr/bin/env python3
"""Stage 2 IR metrics entry point (not implemented yet).

Replace this placeholder with a real measurement script that emits valid JSON
to --output. The report must contain at least status="passed", stage=2, and a
non-empty metrics object backed by the real IR implementation.
"""

from __future__ import annotations

import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true", help="Reduce output")
    parser.add_argument(
        "--output",
        help="Path for the generated Stage 2 IR metrics JSON",
    )
    parser.parse_args()

    print(
        "[Stage 2] BLOCKED: stages/stage2/measure.py is still a placeholder. "
        "Implement real IR measurements and emit JSON to --output; "
        "no metrics were generated.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
