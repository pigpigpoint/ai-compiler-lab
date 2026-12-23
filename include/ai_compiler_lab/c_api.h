#pragma once

#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

enum acl_status_code {
  ACL_STATUS_OK = 0,
  ACL_STATUS_INVALID_ARGUMENT = 1,
  ACL_STATUS_NOT_IMPLEMENTED = 2,
};

int acl_gemm_naive(const float* a,
                   const float* b,
                   float* c,
                   size_t m,
                   size_t n,
                   size_t k);

int acl_gemm_tiled(const float* a,
                   const float* b,
                   float* c,
                   size_t m,
                   size_t n,
                   size_t k);

int acl_relu(const float* x, float* y, size_t n);

int acl_softmax_rows(const float* x,
                     float* y,
                     size_t rows,
                     size_t cols);

const char* acl_status_string(int status);

#ifdef __cplusplus
}
#endif
