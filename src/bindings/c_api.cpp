#include "ai_compiler_lab/c_api.h"

#include "ai_compiler_lab/kernels.hpp"

namespace {

int to_c_status(acl::Status status) {
  switch (status) {
    case acl::Status::ok:
      return ACL_STATUS_OK;
    case acl::Status::invalid_argument:
      return ACL_STATUS_INVALID_ARGUMENT;
    case acl::Status::not_implemented:
      return ACL_STATUS_NOT_IMPLEMENTED;
  }
  return ACL_STATUS_INVALID_ARGUMENT;
}

}  // namespace

extern "C" {

int acl_gemm_naive(const float* a,
                   const float* b,
                   float* c,
                   size_t m,
                   size_t n,
                   size_t k) {
  return to_c_status(acl::gemm_naive(a, b, c, m, n, k));
}

int acl_gemm_tiled(const float* a,
                   const float* b,
                   float* c,
                   size_t m,
                   size_t n,
                   size_t k) {
  return to_c_status(acl::gemm_tiled(a, b, c, m, n, k));
}

int acl_relu(const float* x, float* y, size_t n) {
  return to_c_status(acl::relu(x, y, n));
}

int acl_softmax_rows(const float* x,
                     float* y,
                     size_t rows,
                     size_t cols) {
  return to_c_status(acl::softmax_rows(x, y, rows, cols));
}

const char* acl_status_string(int status) {
  switch (status) {
    case ACL_STATUS_OK:
      return "ACL_STATUS_OK";
    case ACL_STATUS_INVALID_ARGUMENT:
      return "ACL_STATUS_INVALID_ARGUMENT";
    case ACL_STATUS_NOT_IMPLEMENTED:
      return "ACL_STATUS_NOT_IMPLEMENTED";
    default:
      return "ACL_STATUS_UNKNOWN";
  }
}

}  // extern "C"
