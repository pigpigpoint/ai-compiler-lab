#include "ai_compiler_lab/kernels.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace acl {
namespace {

bool valid_gemm_io(const float* a,
                   const float* b,
                   float* c,
                   std::size_t m,
                   std::size_t n,
                   std::size_t k) {
  if (m == 0 || n == 0) {
    return true;
  }
  if (c == nullptr) {
    return false;
  }
  if (k == 0) {
    return true;
  }
  return a != nullptr && b != nullptr;
}

}  // namespace

Status gemm_naive(const float* a,
                  const float* b,
                  float* c,
                  std::size_t m,
                  std::size_t n,
                  std::size_t k) {
  if (!valid_gemm_io(a, b, c, m, n, k)) {
    return Status::invalid_argument;
  }
  if (m == 0 || n == 0) {
    return Status::ok;
  }
  if (k == 0) {
    std::fill(c, c + m * n, 0.0f);
    return Status::ok;
  }

  for (std::size_t i = 0; i < m; ++i) {
    for (std::size_t j = 0; j < n; ++j) {
      float acc = 0.0f;
      for (std::size_t p = 0; p < k; ++p) {
        acc += a[i * k + p] * b[p * n + j];
      }
      c[i * n + j] = acc;
    }
  }
  return Status::ok;
}

Status relu(const float* x, float* y, std::size_t n) {
  if (n == 0) {
    return Status::ok;
  }
  if (x == nullptr || y == nullptr) {
    return Status::invalid_argument;
  }
  for (std::size_t i = 0; i < n; ++i) {
    y[i] = std::max(x[i], 0.0f);
  }
  return Status::ok;
}

Status softmax_rows(const float* x,
                    float* y,
                    std::size_t rows,
                    std::size_t cols) {
  if (rows == 0 || cols == 0) {
    return Status::ok;
  }
  if (x == nullptr || y == nullptr) {
    return Status::invalid_argument;
  }

  for (std::size_t r = 0; r < rows; ++r) {
    const float* row_in = x + r * cols;
    float* row_out = y + r * cols;

    float max_value = -std::numeric_limits<float>::infinity();
    for (std::size_t c = 0; c < cols; ++c) {
      max_value = std::max(max_value, row_in[c]);
    }

    double sum = 0.0;
    for (std::size_t c = 0; c < cols; ++c) {
      const float value = std::exp(row_in[c] - max_value);
      row_out[c] = value;
      sum += static_cast<double>(value);
    }

    if (!(sum > 0.0) || !std::isfinite(sum)) {
      return Status::invalid_argument;
    }

    const float inv_sum = static_cast<float>(1.0 / sum);
    for (std::size_t c = 0; c < cols; ++c) {
      row_out[c] *= inv_sum;
    }
  }
  return Status::ok;
}

}  // namespace acl
