#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[Stage 5] BLOCKED: kernel library, ablation and Roofline verification is not implemented yet.

Replace this file with real checks for:
  - reusable GEMM, stable Softmax and stable LayerNorm APIs;
  - compiler-generated vs hand-written numerical consistency;
  - at least three ablation configurations;
  - reproducible benchmark inputs and Roofline assumptions.
EOF
exit 1
