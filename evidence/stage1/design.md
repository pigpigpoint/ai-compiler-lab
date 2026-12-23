# Stage 1 Design: C++/Python Baseline and Cache-Blocked GEMM

> TEMPLATE / NOT PASSED

This file is a placeholder. Replace it with your real design notes after you
complete the stage implementation. Remove the template marker only when the
design reflects the code that actually exists in the repository.

Suggested structure:

## 1. Problem Statement and Scope
- What exact compiler or kernel problem does this stage solve?
- What is intentionally out of scope?

## 2. Design and Data Structures
- Key IR/API contracts, invariants, and ownership/lifetime rules.
- Inputs, outputs, layouts, dtypes, shapes, and error behavior.

## 3. Algorithms and Lowering/Implementation Details
- Explain row-major C = A * B, overwrite-C semantics, and why the ABI must stay unchanged.
- Describe the i/j/k or i/k/j blocking order, tile sizes, and cache-locality argument.
- Explain how arbitrary m/n/k and non-divisible tails are handled without out-of-bounds access.
- Describe the ctypes binding path, buffer ownership, and Python-side validation.

## 4. Correctness Strategy
- Positive and negative tests, edge cases, tolerances, and reference oracle.

## 5. Performance or Static Evidence
- Commands used, environment, measurement mode, and raw evidence paths.
- If hardware is unavailable, state the fallback explicitly and do not claim
  runtime speedups.

## 6. Risks, Trade-offs, and Next Stage Contract
- Known limitations, failed experiments, and what the next stage can rely on.
