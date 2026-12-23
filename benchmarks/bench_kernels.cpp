#include "ai_compiler_lab/kernels.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <limits>
#include <sstream>
#include <string>
#include <vector>

namespace {

struct Shape {
  std::size_t m;
  std::size_t n;
  std::size_t k;
};

struct RunResult {
  std::string status = "not_run";
  bool correct = false;
  double max_abs_error = 0.0;
  double max_rel_error = 0.0;
  double best_ms = 0.0;
  double median_ms = 0.0;
  double gflops = 0.0;
  std::size_t iterations = 0;
};

struct ShapeResult {
  Shape shape;
  std::size_t iterations = 0;
  RunResult naive;
  RunResult tiled;
  double speedup = 0.0;
};

using GemmFn = acl::Status (*)(const float*,
                               const float*,
                               float*,
                               std::size_t,
                               std::size_t,
                               std::size_t);

constexpr double kAbsTolerance = 1.0e-3;
constexpr double kRelTolerance = 1.0e-4;

std::string status_name(acl::Status status) {
  switch (status) {
    case acl::Status::ok:
      return "ok";
    case acl::Status::invalid_argument:
      return "invalid_argument";
    case acl::Status::not_implemented:
      return "not_implemented";
  }
  return "unknown";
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
    for (std::size_t p = 0; p < k; ++p) {
      const double av = static_cast<double>(a[i * k + p]);
      const float* b_row = b.data() + p * n;
      double* c_row = c.data() + i * n;
      for (std::size_t j = 0; j < n; ++j) {
        c_row[j] += av * static_cast<double>(b_row[j]);
      }
    }
  }
  return c;
}

void verify_output(const std::vector<float>& got,
                   const std::vector<double>& want,
                   RunResult* result) {
  result->correct = true;
  result->max_abs_error = 0.0;
  result->max_rel_error = 0.0;
  if (got.size() != want.size()) {
    result->correct = false;
    result->max_abs_error = std::numeric_limits<double>::infinity();
    result->max_rel_error = std::numeric_limits<double>::infinity();
    return;
  }

  for (std::size_t i = 0; i < got.size(); ++i) {
    const double actual = static_cast<double>(got[i]);
    const double expected = want[i];
    if (!std::isfinite(actual)) {
      result->correct = false;
      result->max_abs_error = std::numeric_limits<double>::infinity();
      result->max_rel_error = std::numeric_limits<double>::infinity();
      return;
    }
    const double abs_error = std::fabs(actual - expected);
    const double rel_error =
        abs_error / std::max(1.0, std::fabs(expected));
    result->max_abs_error = std::max(result->max_abs_error, abs_error);
    result->max_rel_error = std::max(result->max_rel_error, rel_error);
    if (abs_error > kAbsTolerance + kRelTolerance * std::fabs(expected)) {
      result->correct = false;
      return;
    }
  }
}

std::size_t iterations_for(const Shape& shape) {
  const std::uint64_t flops =
      2ULL * static_cast<std::uint64_t>(shape.m) *
      static_cast<std::uint64_t>(shape.n) *
      static_cast<std::uint64_t>(shape.k);
  if (flops == 0) {
    return 1;
  }
  const std::uint64_t target = 160000000ULL;
  const std::size_t computed =
      static_cast<std::size_t>(target / std::max<std::uint64_t>(1, flops));
  return std::max<std::size_t>(1, std::min<std::size_t>(50, computed));
}

RunResult run_kernel(GemmFn fn,
                     const std::vector<float>& a,
                     const std::vector<float>& b,
                     const std::vector<double>& oracle,
                     const Shape& shape,
                     std::size_t iterations) {
  RunResult result;
  result.iterations = iterations;

  std::vector<float> c(shape.m * shape.n, -9999.0f);
  const acl::Status status =
      fn(a.data(), b.data(), c.data(), shape.m, shape.n, shape.k);
  result.status = status_name(status);
  if (status != acl::Status::ok) {
    return result;
  }

  verify_output(c, oracle, &result);
  if (!result.correct) {
    return result;
  }

  // One warm-up iteration is intentionally not timed.
  fn(a.data(), b.data(), c.data(), shape.m, shape.n, shape.k);

  std::vector<double> durations_ms;
  durations_ms.reserve(iterations);
  for (std::size_t i = 0; i < iterations; ++i) {
    const auto start = std::chrono::steady_clock::now();
    const acl::Status timed_status =
        fn(a.data(), b.data(), c.data(), shape.m, shape.n, shape.k);
    const auto stop = std::chrono::steady_clock::now();
    if (timed_status != acl::Status::ok) {
      result.correct = false;
      result.status = status_name(timed_status);
      return result;
    }
    const double elapsed_ms =
        std::chrono::duration<double, std::milli>(stop - start).count();
    durations_ms.push_back(elapsed_ms);
  }

  std::sort(durations_ms.begin(), durations_ms.end());
  result.best_ms = durations_ms.front();
  if (durations_ms.size() % 2 == 1) {
    result.median_ms = durations_ms[durations_ms.size() / 2];
  } else {
    const std::size_t mid = durations_ms.size() / 2;
    result.median_ms = 0.5 * (durations_ms[mid - 1] + durations_ms[mid]);
  }

  const double flops = 2.0 * static_cast<double>(shape.m) *
                       static_cast<double>(shape.n) *
                       static_cast<double>(shape.k);
  result.gflops = flops / (result.best_ms * 1.0e6);
  return result;
}

std::string implementation_json(const RunResult& result) {
  std::ostringstream out;
  out << std::fixed << std::setprecision(6);
  out << "{"
      << "\"status\":\"" << result.status << "\","
      << "\"correct\":" << (result.correct ? "true" : "false") << ","
      << "\"max_abs_error\":" << result.max_abs_error << ","
      << "\"max_rel_error\":" << result.max_rel_error << ","
      << "\"best_ms\":" << result.best_ms << ","
      << "\"median_ms\":" << result.median_ms << ","
      << "\"gflops\":" << result.gflops << ","
      << "\"iterations\":" << result.iterations << "}";
  return out.str();
}

std::vector<Shape> select_shapes(bool quick) {
  if (quick) {
    return {
        {64, 64, 64},
        {128, 128, 128},
        {256, 256, 256},
        {257, 129, 113},
    };
  }
  return {
      {64, 64, 64},
      {128, 128, 128},
      {256, 256, 256},
      {257, 129, 113},
      {384, 384, 384},
      {512, 256, 768},
  };
}

void print_usage(const char* argv0) {
  std::fprintf(stderr,
               "Usage: %s [--quick|--full] [--help]\n",
               argv0);
}

}  // namespace

int main(int argc, char** argv) {
  bool quick = true;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--quick") {
      quick = true;
    } else if (arg == "--full") {
      quick = false;
    } else if (arg == "--help" || arg == "-h") {
      print_usage(argv[0]);
      return 0;
    } else {
      std::fprintf(stderr, "Unknown argument: %s\n", arg.c_str());
      print_usage(argv[0]);
      return 2;
    }
  }

  const std::vector<Shape> shapes = select_shapes(quick);
  std::vector<ShapeResult> results;
  results.reserve(shapes.size());

  bool all_correct = true;
  std::vector<double> speedups;
  for (const Shape& shape : shapes) {
    ShapeResult shape_result;
    shape_result.shape = shape;
    shape_result.iterations = iterations_for(shape);

    const std::vector<float> a = make_data(shape.m * shape.k, 0.25f);
    const std::vector<float> b = make_data(shape.k * shape.n, -0.5f);
    const std::vector<double> oracle =
        gemm_oracle(a, b, shape.m, shape.n, shape.k);

    shape_result.naive = run_kernel(&acl::gemm_naive,
                                    a,
                                    b,
                                    oracle,
                                    shape,
                                    shape_result.iterations);
    shape_result.tiled = run_kernel(&acl::gemm_tiled,
                                    a,
                                    b,
                                    oracle,
                                    shape,
                                    shape_result.iterations);

    all_correct = all_correct && shape_result.naive.correct &&
                  shape_result.tiled.correct;
    if (shape_result.naive.correct && shape_result.tiled.correct &&
        shape_result.tiled.best_ms > 0.0) {
      shape_result.speedup =
          shape_result.naive.best_ms / shape_result.tiled.best_ms;
      speedups.push_back(shape_result.speedup);
    }
    results.push_back(shape_result);
  }

  double best_speedup = 0.0;
  double min_speedup = speedups.empty()
                           ? 0.0
                           : std::numeric_limits<double>::infinity();
  double geomean_speedup = 0.0;
  if (!speedups.empty()) {
    best_speedup = *std::max_element(speedups.begin(), speedups.end());
    min_speedup = *std::min_element(speedups.begin(), speedups.end());
    double log_sum = 0.0;
    for (double value : speedups) {
      log_sum += std::log(value);
    }
    geomean_speedup = std::exp(log_sum / static_cast<double>(speedups.size()));
  }

  std::cout << std::fixed << std::setprecision(6);
  std::cout << "{\n"
            << "  \"schema_version\": 1,\n"
            << "  \"measurement_mode\": \"native\",\n"
            << "  \"kernel_threads\": 1,\n"
            << "  \"all_correct\": "
            << (all_correct ? "true" : "false") << ",\n"
            << "  \"shapes\": [\n";
  for (std::size_t index = 0; index < results.size(); ++index) {
    const ShapeResult& item = results[index];
    std::cout << "    {\n"
              << "      \"name\": \"" << item.shape.m << "x"
              << item.shape.n << "x" << item.shape.k << "\",\n"
              << "      \"m\": " << item.shape.m << ",\n"
              << "      \"n\": " << item.shape.n << ",\n"
              << "      \"k\": " << item.shape.k << ",\n"
              << "      \"iterations\": " << item.iterations << ",\n"
              << "      \"speedup_tiled_over_naive\": " << item.speedup
              << ",\n"
              << "      \"implementations\": {\n"
              << "        \"gemm_naive\": "
              << implementation_json(item.naive) << ",\n"
              << "        \"gemm_tiled\": "
              << implementation_json(item.tiled) << "\n"
              << "      }\n"
              << "    }" << (index + 1 == results.size() ? "" : ",")
              << "\n";
  }
  std::cout << "  ],\n"
            << "  \"summary\": {\n"
            << "    \"best_speedup\": " << best_speedup << ",\n"
            << "    \"min_speedup\": " << min_speedup << ",\n"
            << "    \"geomean_speedup\": " << geomean_speedup << "\n"
            << "  }\n"
            << "}\n";

  return all_correct ? 0 : 3;
}
