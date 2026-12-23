#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[Stage 4] BLOCKED: lowering, tiling and bufferization verification is not implemented yet.

Replace this file with real checks for:
  - legalization and conversion patterns;
  - configurable tiling / vectorization / scheduling;
  - bufferization, alignment, boundary and workspace rules;
  - generated low-level IR or code correctness;
  - explicit native or fallback evidence policy.
EOF
exit 1
