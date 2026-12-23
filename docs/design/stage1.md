# Stage 1 任务书：C++/Python 工程基线、绑定与 Cache-Blocked GEMM

> 这是第一关的任务书与验收边界，不是实现答案。
> 第一关由学习者独立完成；完成并被门禁认可后，才能解锁 Stage 2。

## 1. 关卡目标

把最小算子工程做成可构建、可测试、可跨语言调用、可基准测试、可复现的
C++/Python 工程基线，并用真实数据证明 cache-blocked `gemm_tiled` 相对
`gemm_naive` 的收益。

## 2. 公开接口与边界语义

### 2.1 C++ 接口

头文件：`include/ai_compiler_lab/kernels.hpp`

```cpp
Status gemm_tiled(const float* a,
                  const float* b,
                  float* c,
                  std::size_t m,
                  std::size_t n,
                  std::size_t k);
```

要求：

- 行主序，计算 `C[m, n] = A[m, k] * B[k, n]`；
- 当 `m > 0` 且 `n > 0` 时必须覆盖写 `C`；
- `k == 0` 时输出全零矩阵；
- 保持与 `gemm_naive` 完全一致的边界行为：
  - `m == 0` 或 `n == 0` 时直接返回 `Status::ok`；
  - `c == nullptr` 返回 `invalid_argument`；
  - `k > 0` 时 `a == nullptr` 或 `b == nullptr` 返回 `invalid_argument`；
- 任意 `m/n/k`（非方阵、非整除瓦片尺寸）都不得越界访问；
- 不改变公开函数签名、头文件 ABI 或 C ABI。

### 2.2 Python 绑定

文件：`src/bindings/ai_compiler_lab.py`

需要通过 `ctypes` 调用 C ABI 的 `acl_gemm_tiled`，保持与 `gemm_naive`
一致的参数校验、`out` 缓冲区处理和错误码到异常的映射。

### 2.3 C ABI

头文件：`include/ai_compiler_lab/c_api.h`

`acl_gemm_tiled` 已声明并导出，不要修改其签名。

## 3. 实现思路提示（非完整答案）

- 采用 `i / j / k` 或 `i / k / j` 的循环分块顺序；
- 选择能放入 CPU 缓存的 tile 尺寸，避免大矩阵随机访存；
- 让最内层循环沿连续内存方向访问，提升缓存命中与向量化机会；
- 对 `m/n/k` 不能整除 tile 的尾块做显式边界裁剪；
- 正确性优先：先用简单、清晰的实现通过全部边界测试，再调整 tile 尺寸和
  循环顺序；
- 记录不同 tile 配置的选择依据，不要只写“调大后更快”。

## 4. 测试要求

实现后必须让以下测试全部通过：

- `tests/test_kernels.cpp`：覆盖参考实现与 `gemm_tiled`，包含非方阵、
  非整除尺寸、`k=0`、非法指针和与参考实现的一致性；
- `tests/test_bindings.py`：覆盖 Python 绑定、`out` 缓冲区和异常路径；
- CTest 目标：`reference_kernels`、`python_bindings`、`stage1_gate`、
  `stage1_python_gate`。

推荐命令：

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
ctest --test-dir build --output-on-failure \
  -R "^(reference_kernels|python_bindings|stage1_gate|stage1_python_gate)$"
```

## 5. Benchmark 要求

使用仓库基准脚本生成真实报告：

```bash
python3 benchmarks/bench_kernels.py --quick --min-speedup 1.1 --quiet \
  --output evidence/stage1/benchmark.json
```

通过条件：

- `status` 为 `passed`；
- `measurement_mode` 为 `native`；
- 正确性全部通过；
- `best_speedup >= 1.1`；
- `geomean_speedup >= 1.0`；
- 不允许使用 fallback，不允许手写伪造性能数据。

报告应保留真实环境信息、形状列表和原始比较结果，便于复盘。

## 6. 设计与复盘要求

完成后填写：

- `evidence/stage1/design.md`（不少于 500 字符）：数据布局、分块顺序与
  tile 选择、边界处理、数值误差、绑定设计、预期瓶颈；
- `evidence/stage1/retrospective.md`（不少于 250 字符）：实际指标、踩坑、
  失败实验、未解决问题与对 Stage 2 的输入契约；
- 两份文档都必须移除 `TEMPLATE / NOT PASSED` 标记。

## 7. 通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 1
python3 tools/gate.py unlock --stage 1
python3 tools/gate.py status
```

`unlock` 会自动运行构建、测试与测量，写入真实 `tests.txt`，并重新校验全部
证据。只有全部通过，Stage 2 才会变为 `ACTIVE`。

## 8. 本关禁止事项

- 不要提前实现或解锁 Stage 2；
- 不要修改 `questline.json` 降低阈值；
- 不要手工编辑 `.quest/state.json`；
- 不要把未实测的目标硬件数字写进报告；
- 不要改动公开 ABI 绕过测试。
