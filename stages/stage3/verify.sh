#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[Stage 3] BLOCKED: graph optimization and fusion verification is not implemented yet.

This file is a user-implementation entry point, not a passing test.
Replace it with real checks for:
  - constant folding, DCE, CSE and layout propagation;
  - matmul+bias+relu and elementwise-chain fusion;
  - fusion legality and numerical equivalence;
  - fused vs unfused correctness before benchmarking.
EOF
exit 1
