#!/usr/bin/env bash
set -euo pipefail

cat >&2 <<'EOF'
[Stage 2] BLOCKED: IR verifier / pass verification is not implemented yet.

This file is a user-implementation entry point, not a passing test.
Replace it with real checks for:
  - custom AI dialect or explicitly documented equivalent IR;
  - verifier positive/negative cases;
  - importer and canonicalization / CSE / constant-folding passes;
  - IR regression checks and stage 2 metrics.

The gate will only unlock Stage 3 after this script exits 0 and all Stage 2
evidence passes validation.
EOF
exit 1
