#include "ai_compiler_lab/kernels.hpp"

#include <algorithm>

namespace acl {

Status gemm_tiled(const float* a,
                  const float* b,
                  float* c,
                  std::size_t m,
                  std::size_t n,
                  std::size_t k) {
  // Keep the same edge-case semantics as gemm_naive.
  if (m == 0 || n == 0) {
    return Status::ok;
  }
  if (c == nullptr) {
    return Status::invalid_argument;
  }
  if (k == 0) {
    std::fill(c, c + m * n, 0.0f);
    return Status::ok;
  }
  if (a == nullptr || b == nullptr) {
    return Status::invalid_argument;
  }

  // TODO(Stage 1): implement cache-blocked GEMM.
  //
  // Requirements:
  //   - Row-major layout, C = A * B, overwrite C.
  //   - Handle arbitrary m/n/k, including non-square and non-divisible sizes.
  //   - Suggested starting point: block i, j, k into cache-friendly tiles,
  //     accumulate into C, and keep the inner loop contiguous in memory.
  //   - Do not change the public signature.
  return Status::not_implemented;
}

}  // namespace acl
