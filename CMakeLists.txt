cmake_minimum_required(VERSION 3.20)

project(ai_compiler_lab VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

option(AI_COMPILER_LAB_ENABLE_NATIVE "Compile with -march=native for local tuning" OFF)
option(AI_COMPILER_LAB_BUILD_BENCHMARKS "Build the benchmark executable" ON)

find_package(Python3 COMPONENTS Interpreter REQUIRED)

add_library(ai_compiler_lab SHARED
  src/kernels/reference/reference.cpp
  src/kernels/optimized.cpp
  src/bindings/c_api.cpp
)

target_include_directories(ai_compiler_lab
  PUBLIC
    ${CMAKE_CURRENT_SOURCE_DIR}/include
)

target_compile_options(ai_compiler_lab PRIVATE
  -Wall
  -Wextra
  -Wpedantic
)

if(AI_COMPILER_LAB_ENABLE_NATIVE)
  target_compile_options(ai_compiler_lab PRIVATE -march=native)
endif()

enable_testing()

add_executable(test_kernels tests/test_kernels.cpp)
target_link_libraries(test_kernels PRIVATE ai_compiler_lab)
target_compile_options(test_kernels PRIVATE -Wall -Wextra -Wpedantic)

# The reference suite must pass from the first checkout. The stage 1 suite is
# the quest gate: it intentionally fails until gemm_tiled is implemented.
add_test(NAME reference_kernels COMMAND test_kernels --suite reference)
add_test(NAME stage1_gate COMMAND test_kernels --suite stage1)

add_test(
  NAME python_bindings
  COMMAND Python3::Interpreter
          ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_bindings.py
          --suite reference
)
add_test(
  NAME stage1_python_gate
  COMMAND Python3::Interpreter
          ${CMAKE_CURRENT_SOURCE_DIR}/tests/test_bindings.py
          --suite stage1
)
set_tests_properties(python_bindings stage1_python_gate PROPERTIES
  ENVIRONMENT "ACL_LIBRARY_PATH=$<TARGET_FILE:ai_compiler_lab>"
)

if(AI_COMPILER_LAB_BUILD_BENCHMARKS)
  add_executable(acl_bench_kernels benchmarks/bench_kernels.cpp)
  target_link_libraries(acl_bench_kernels PRIVATE ai_compiler_lab)
  target_compile_options(acl_bench_kernels PRIVATE
    -Wall
    -Wextra
    -Wpedantic
  )
endif()
