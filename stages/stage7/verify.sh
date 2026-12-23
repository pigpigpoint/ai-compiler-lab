#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[Stage 7] BLOCKED: framework integration and quantization verification is not implemented yet.

Replace this file with real checks for the chosen PyTorch/ONNX import path
(or an explicitly documented substitute when dependencies are absent),
operator coverage and fallback accounting, INT8 PTQ calibration, and FP32 vs
INT8 accuracy/latency evaluation. Produce evidence/stage7/accuracy.json from
real runs.
EOF
exit 1
