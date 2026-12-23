# Stage 4 Design: Lowering、Tiling、向量化、Bufferization 与内存规划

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
- Describe the exact IR/API/backend contract implemented in this stage.
- Record algorithm choices, legality conditions, and edge-case handling.
- Record measurement mode (native or explicit fallback) and evidence paths.

## 4. Correctness Strategy
- Positive and negative tests, edge cases, tolerances, and reference oracle.

## 5. Performance or Static Evidence
- Commands used, environment, measurement mode, and raw evidence paths.
- If hardware is unavailable, state the fallback explicitly and do not claim
  runtime speedups.

## 6. Risks, Trade-offs, and Next Stage Contract
- Known limitations, failed experiments, and what the next stage can rely on.
