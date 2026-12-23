#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[Stage 6] BLOCKED: second-backend verification is not implemented yet.

Choose Triton/GPU or another concrete target backend. Replace this file with
real checks for MatMul and a fused Softmax/LayerNorm path. If hardware is not
available, verify static code generation explicitly and mark the result as a
fallback; never fabricate target-hardware speedups.
EOF
exit 1
