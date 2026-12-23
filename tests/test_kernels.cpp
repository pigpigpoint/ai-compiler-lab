#include "ai_compiler_lab/kernels.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <limits>
#include <string>
#include <vector>

namespace {

int g_failures = 0;

void check(bool condition, const std::string& message) {
  if (!condition) {
    ++g_failures;
    std::fprintf(stderr, "  [FAIL] %s\n", message.c_str());
  }
}

std::vector<float> make_data(std::size_t count, float bias) {
  std::vector<float> values(count);
  for (std::size_t i = 0; i < count; ++i) {
    const int raw = static_cast<int>((i * 13U + 5U) % 29U) - 14;
    values[i] = (static_cast<float>(raw) + bias) * 0.0625f;
  }
  return values;
}

std::vector<double> gemm_oracle(const std::vector<float>& a,
                                const std::vector<float>& b,
                                std::size_t m,
                                std::size_t n,
                                std::size_t k) {
  std::vector<double> c(m * n, 0.0);
  for (std::size_t i = 0; i < m; ++i) {
    for (std::size_t j = 0; j < n; ++j) {
      double acc = 0.0;
      for (std::size_t p = 0; p < k; ++p) {
        acc += static_cast<double>(a[i * k + p]) *
               static_cast<double>(b[p * n + j]);
      }
      c[i * n + j] = acc;
    }
  }
  return c;
}

void compare_gemm_output(const std::vector<float>& got,
                         const std::vector<double>& want,
                         const std::string& label) {
  check(got.size() == want.size(), label + ": output size mismatch");
  if (got.size() != want.size()) {
    return;
  }

  double max_abs = 0.0;
  std::size_t first_bad = got.size();
  for (std::size_t i = 0; i < got.size(); ++i) {
    const double abs_error =
        std::fabs(static_cast<double>(got[i]) - want[i]);
    max_abs = std::max(max_abs, abs_error);
    const double tolerance = 1.0e-4 + 1.0e-5 * std::fabs(want[i]);
    if (first_bad == got.size() &&
        (!std::isfinite(got[i]) || abs_error > tolerance)) {
      first_bad = i;
    }
  }

  check(first_bad == got.size(),
        label + ": max_abs_error=" + std::to_string(max_abs) +
            ", first_bad_index=" + std::to_string(first_bad));
}

using GemmFn = acl::Status (*)(const float*,
                               const float*,
                               float*,
                               std::size_t,
                               std::size_t,
                               std::size_t);

void test_gemm_shapes(GemmFn fn, const std::string& name) {
  const std::size_t shapes[][3] = {
      {1, 1, 1},
      {4, 3, 5},
      {7, 11, 13},
      {17, 31, 19},
      {65, 129, 33},
      {130, 66, 19},
  };

  for (const auto& shape : shapes) {
    const std::size_t m = shape[0];
    const std::size_t n = shape[1];
    const std::size_t k = shape[2];
    const std::string label = name + "(" + std::to_string(m) + "x" +
                              std::to_string(n) + "x" + std::to_string(k) +
                              ")";
    const std::vector<float> a = make_data(m * k, 0.25f);
    const std::vector<float> b = make_data(k * n, -0.5f);
    // A non-zero sentinel verifies that every output element is overwritten.
    std::vector<float> c(m * n, -9999.0f);

    const acl::Status status = fn(a.data(), b.data(), c.data(), m, n, k);
    check(status == acl::Status::ok, label + ": unexpected status");
    if (status != acl::Status::ok) {
      continue;
    }

    compare_gemm_output(c, gemm_oracle(a, b, m, n, k), label);
  }
}

void test_gemm_edge_cases(GemmFn fn, const std::string& name) {
  std::vector<float> a = {1.0f};
  std::vector<float> b = {2.0f};
  std::vector<float> c(3 * 4, 7.0f);

  check(fn(nullptr, nullptr, nullptr, 0, 5, 3) == acl::Status::ok,
        name + ": m == 0 must be a no-op");
  check(fn(nullptr, nullptr, nullptr, 5, 0, 3) == acl::Status::ok,
        name + ": n == 0 must be a no-op");
  check(fn(nullptr, nullptr, c.data(), 3, 4, 0) == acl::Status::ok,
        name + ": k == 0 must succeed without reading A or B");
  check(std::all_of(c.begin(), c.end(),
                    [](float value) { return value == 0.0f; }),
        name + ": k == 0 must produce zeros");

  check(fn(nullptr, b.data(), c.data(), 1, 1, 1) ==
            acl::Status::invalid_argument,
        name + ": null A must be rejected");
  check(fn(a.data(), nullptr, c.data(), 1, 1, 1) ==
            acl::Status::invalid_argument,
        name + ": null B must be rejected");
  check(fn(a.data(), b.data(), nullptr, 1, 1, 1) ==
            acl::Status::invalid_argument,
        name + ": null C must be rejected");
  check(fn(a.data(), b.data(), nullptr, 1, 1, 0) ==
            acl::Status::invalid_argument,
        name + ": null C must be rejected even when k == 0");
}

void test_naive_gemm() {
  test_gemm_shapes(&acl::gemm_naive, "gemm_naive");
  test_gemm_edge_cases(&acl::gemm_naive, "gemm_naive");
}

void test_tiled_gemm() {
  test_gemm_shapes(&acl::gemm_tiled, "gemm_tiled");
  test_gemm_edge_cases(&acl::gemm_tiled, "gemm_tiled");
}

void test_relu() {
  const std::vector<float> x = {-2.0f, -0.5f, 0.0f, 0.75f, 3.5f,
                                -std::numeric_limits<float>::infinity()};
  const std::vector<float> expected = {0.0f, 0.0f, 0.0f, 0.75f, 3.5f,
                                       0.0f};
  std::vector<float> y(x.size(), -42.0f);

  check(acl::relu(x.data(), y.data(), x.size()) == acl::Status::ok,
        "relu: out-of-place call failed");
  for (std::size_t i = 0; i < x.size(); ++i) {
    check(y[i] == expected[i],
          "relu: wrong value at index " + std::to_string(i));
  }

  std::vector<float> in_place = x;
  check(acl::relu(in_place.data(), in_place.data(), in_place.size()) ==
            acl::Status::ok,
        "relu: in-place call failed");
  check(in_place == expected, "relu: in-place result is wrong");

  check(acl::relu(nullptr, nullptr, 0) == acl::Status::ok,
        "relu: zero-length call must succeed");
  check(acl::relu(nullptr, y.data(), 1) == acl::Status::invalid_argument,
        "relu: null input must be rejected");
  check(acl::relu(x.data(), nullptr, 1) == acl::Status::invalid_argument,
        "relu: null output must be rejected");
}

void test_softmax_rows() {
  const std::size_t rows = 3;
  const std::size_t cols = 4;
  const float input[rows * cols] = {
      1000.0f, 1001.0f, 999.0f, 1000.0f,
      -3.0f,   -3.0f,   -3.0f, -3.0f,
      -1000.0f, 1000.0f, 0.0f, 500.0f,
  };
  float output[rows * cols] = {};

  check(acl::softmax_rows(input, output, rows, cols) == acl::Status::ok,
        "softmax_rows: normal call failed");

  for (std::size_t r = 0; r < rows; ++r) {
    float max_value = -std::numeric_limits<float>::infinity();
    for (std::size_t c = 0; c < cols; ++c) {
      max_value = std::max(max_value, input[r * cols + c]);
    }

    double sum = 0.0;
    double expected[cols] = {};
    for (std::size_t c = 0; c < cols; ++c) {
      expected[c] = std::exp(static_cast<double>(input[r * cols + c] -
                                                max_value));
      sum += expected[c];
    }

    double row_sum = 0.0;
    for (std::size_t c = 0; c < cols; ++c) {
      const double want = expected[c] / sum;
      const double got = static_cast<double>(output[r * cols + c]);
      row_sum += got;
      check(std::isfinite(got), "softmax_rows: non-finite output");
      check(got >= 0.0, "softmax_rows: negative output");
      check(std::fabs(got - want) <= 1.0e-6,
            "softmax_rows: wrong probability at row " +
                std::to_string(r) + ", col " + std::to_string(c));
    }
    check(std::fabs(row_sum - 1.0) <= 1.0e-5,
          "softmax_rows: row sum is not 1 at row " + std::to_string(r));
  }

  const float single_in = 42.0f;
  float single_out = 0.0f;
  check(acl::softmax_rows(&single_in, &single_out, 1, 1) == acl::Status::ok &&
            std::fabs(single_out - 1.0f) <= 1.0e-6f,
        "softmax_rows: single-column row must be 1");

  float scratch = 0.0f;
  check(acl::softmax_rows(nullptr, output, 0, cols) == acl::Status::ok,
        "softmax_rows: rows == 0 must succeed");
  check(acl::softmax_rows(input, nullptr, rows, 0) == acl::Status::ok,
        "softmax_rows: cols == 0 must succeed");
  check(acl::softmax_rows(nullptr, &scratch, 1, 1) ==
            acl::Status::invalid_argument,
        "softmax_rows: null input must be rejected");
  check(acl::softmax_rows(input, nullptr, 1, 1) ==
            acl::Status::invalid_argument,
        "softmax_rows: null output must be rejected");
}

void run_reference_suite() {
  test_naive_gemm();
  test_relu();
  test_softmax_rows();
}

void run_stage1_suite() {
  test_tiled_gemm();
}

}  // namespace

int main(int argc, char** argv) {
  std::string suite = "all";
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--suite" && i + 1 < argc) {
      suite = argv[++i];
    } else {
      std::fprintf(stderr,
                   "Usage: %s [--suite reference|stage1|all]\n",
                   argv[0]);
      return 2;
    }
  }

  if (suite != "reference" && suite != "stage1" && suite != "all") {
    std::fprintf(stderr, "Unknown suite: %s\n", suite.c_str());
    return 2;
  }

  std::printf("Running C++ kernel suite: %s\n", suite.c_str());
  if (suite == "reference" || suite == "all") {
    std::printf("[suite] reference\n");
    run_reference_suite();
  }
  if (suite == "stage1" || suite == "all") {
    std::printf("[suite] stage1 (gemm_tiled)\n");
    run_stage1_suite();
  }

  if (g_failures != 0) {
    std::fprintf(stderr, "FAILED: %d check(s) failed\n", g_failures);
    return 1;
  }
  std::printf("PASS: all checks succeeded\n");
  return 0;
}
