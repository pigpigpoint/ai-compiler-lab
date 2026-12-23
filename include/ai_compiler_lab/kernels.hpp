#pragma once

#include <cstddef>

namespace acl {

enum class Status {
  ok = 0,
  invalid_argument = 1,
  not_implemented = 2,
};

// Row-major GEMM: C[m, n] = A[m, k] * B[k, n].
// The output buffer C is always overwritten when m > 0 and n > 0.
// For k == 0 the result is the zero matrix.
Status gemm_naive(const float* a,
                  const float* b,
                  float* c,
                  std::size_t m,
                  std::size_t n,
                  std::size_t k);

// Cache-blocked GEMM with the same ABI and semantics as gemm_naive.
// Stage 1 quest: implement this in src/kernels/optimized.cpp.
Status gemm_tiled(const float* a,
                  const float* b,
                  float* c,
                  std::size_t m,
                  std::size_t n,
                  std::size_t k);

// Element-wise ReLU, supporting x == y.
Status relu(const float* x, float* y, std::size_t n);

// Numerically stable row-wise softmax.
Status softmax_rows(const float* x,
                    float* y,
                    std::size_t rows,
                    std::size_t cols);

}  // namespace acl
