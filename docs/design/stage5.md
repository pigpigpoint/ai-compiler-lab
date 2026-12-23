# Stage 5 任务书：加速库、手写算子优化与 Roofline

> 这是第五关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 4 为 `COMPLETED` 后，Stage 5 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 5 |
| slug | `kernel-library-roofline` |
| 主题 | 可复用算子库、编译器/手写对比、消融实验与 Roofline |
| 前置 | Stage 4 `COMPLETED` |
| 建议投入 | 1–2 周（业余时间） |
| 测量方式 | 主机真实执行，`measurement_mode: "native"` |
| 硬阈值 | `best_speedup >= 1.1`，`geomean_speedup >= 1.0` |
| fallback | **禁止** |
| 硬证据 | `tests.txt`、`benchmark.json`、`roofline.md`、`design.md`、`retrospective.md` |
| 解锁条件 | `check --stage 5` 为 READY，且 `unlock --stage 5` 全部通过 |

本关不允许 fallback：必须在本机真实运行 reference、compiler 生成路径和
手写优化路径，并给出可复现的性能与正确性数据。

## 1. 关卡目标与岗位能力意义

把 Stage 4 的 Lowering 能力沉淀为可复用算子库，并建立性能工程方法：

- 提供稳定算子库 API，至少覆盖 GEMM、Softmax、LayerNorm；
- 同时存在 compiler 生成路径与手写优化路径，并保证数值一致；
- 完成至少 3 组消融实验，解释每个优化项的独立贡献；
- 用 Roofline 解释算子处于计算受限、带宽受限还是调度/开销受限；
- 区分实测运行时性能、静态估算与理论假设，不混淆三者。

对应 AI 编译器/加速库岗位的常见能力：高性能 GEMM、微内核、数值稳定实现、
编译器与手写 kernel 取舍、消融实验、Roofline、带宽与算术强度分析。

## 2. 前置依赖与严格顺序

开始前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 4
```

要求：

- Stage 4 必须为 `COMPLETED`，Stage 5 必须为 `ACTIVE`；
- 复用 Stage 4 冻结的 lowering 入口、tiling/向量化参数、buffer 所有权与
  正确性 oracle；
- 复用 Stage 3 的融合语义与容差声明；
- 不修改 Stage 1–4 已有公开 ABI、既有测试和证据；
- 不修改 `questline.json` 或 `.quest/state.json`；
- 不提前实现 Stage 6 的 Triton/第二后端。

本关是纯 native 关卡：即使机器只有 CPU，也必须真实执行。不能因为“没有
GPU”而改用静态指标、理论 FLOPs 或 Roofline 估算替代 benchmark。

## 3. 本关知识点清单

- GEMM 分块、微内核、寄存器分块与数据复用；
- Softmax 数值稳定实现（减最大值、防溢出、归约顺序与误差）；
- LayerNorm 数值稳定实现（均值/方差、eps、归约与误差）；
- 编译器生成 kernel 与手写 kernel 的取舍；
- 消融实验（ablation）：控制变量、独立贡献与交互效应；
- 基准测试方法：warm-up、重复采样、中位数/最小值、线程与环境记录；
- Roofline 模型：算术强度、峰值带宽、峰值算力、拐点；
- 计算受限、带宽受限与 launch/调度/开销受限的判断；
- 理论估算与实测值的差异、测量不确定性与假设边界。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `kernels/` 或独立内部模块：算子库 API、手写 GEMM/Softmax/LayerNorm、
  compiler 生成路径适配；
- `runtime/`：buffer 分配、线程/并行控制、计时与正确性桥接；
- `tests/` 或 `tests/stage5/`：算子库 API、数值稳定性、编译器/手写一致性；
- `stages/stage5/verify.sh`：本关验证入口；
- `stages/stage5/benchmark.py`：native 基准与消融实验入口；
- `evidence/stage5/`：只放本关证据，不覆盖其他关卡。

API 约束：

- 算子库接口必须稳定、可重复调用、错误语义清晰；
- 不破坏 Stage 1 的 `gemm_naive` / `gemm_tiled` 公开 ABI；
- 若新增 C++ 接口，应放在独立命名空间或内部头文件中，不修改既有公开签名；
- 每个算子必须声明支持的 dtype、shape、布局、容差和失败条件；
- 不能把“手写路径”实现成对 compiler 路径的直接调用，反之亦然。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage5/verify.sh
python3 stages/stage5/benchmark.py --quick --quiet --output evidence/stage5/benchmark.json
```

因此：

- `verify.sh` 必须可从仓库根目录执行，以退出码 0 结束，并输出清晰 PASS 摘要；
- `benchmark.py` 必须支持 `--quick`、`--quiet`、`--output <path>`；
- 必须真实执行 reference、compiler、handwritten 三条路径；
- 必须真实执行至少 3 组消融配置；
- 不依赖 GPU、Triton、MLIR、PyTorch 或网络；必须能在当前 CPU 环境运行；
- 脚本不能修改 `.quest/state.json`，不能自动调用 `unlock`。

## 5. 必须完成的交付物

### 5.1 可复用算子库

至少提供以下算子，接口清晰、可被测试与 benchmark 复用：

1. **GEMM**：支持至少一个训练/推理常用形状集合，包含非方阵与非整除尺寸；
2. **Softmax**：至少支持一个指定 axis，数值稳定，处理大值/极小值；
3. **LayerNorm**：至少支持一个归一化维度，包含 `eps` 与广播语义。

每个算子都需要：

- 明确的输入/输出 shape、dtype、布局；
- 明确的错误返回（非法 shape、nullptr、不支持的 dtype 等）；
- reference 实现作为 oracle；
- 至少一个优化实现；
- 容器/边界语义写进 `design.md`。

### 5.2 编译器生成 vs 手写路径

必须同时存在两条可执行路径：

- **compiler 路径**：来自 Stage 4 的 lower/生成逻辑，参数可配置；
- **handwritten 路径**：独立手写优化实现（例如微内核 + 分块 + 向量化）；

测试要求：

- 两条路径与 reference 在声明容差内一致；
- benchmark 中三条路径（reference/compiler/handwritten）使用相同输入、
  相同形状、相同线程数、相同编译优化级别；
- 不能故意放慢 baseline 或让某一路径直接调用另一路径来制造差异；
- 结果必须被实际使用，避免编译器把计算优化掉。

### 5.3 数值稳定性测试

至少覆盖：

- Softmax：大正数（如 `1e4`）、大负数（如 `-1e4`）、全相等、单元素、
  含 `-inf`/`+inf` 的明确边界行为；
- LayerNorm：方差接近 0、`eps` 生效、常量输入、极端尺度输入；
- 输出不得出现非预期 NaN/Inf；
- 声明并记录 `rtol`/`atol`、最大绝对误差与最大相对误差；
- 归约顺序变化导致误差时，必须记录在 `design.md`。

### 5.4 至少 3 组消融实验

消融实验必须控制变量、真实执行、可复现。至少覆盖以下三类：

1. **分块尺寸消融**：至少 2–3 个 tile 配置，保持其他条件一致；
2. **向量化/循环顺序消融**：标量 vs 向量、或不同循环顺序；
3. **融合/调度消融**：例如 `matmul + bias + relu` 融合 vs 非融合、
   或不同调度/双缓冲配置。

每组消融需要记录：

- 实验变量与固定条件；
- 每个配置的正确性与耗时；
- 相对 baseline 的加速比；
- 收益拐点、收益递减或性能回退的解释。

### 5.5 Roofline 分析

`evidence/stage5/roofline.md` 至少包含：

- 每个主要算子的 FLOPs 与访存量估算方法；
- 算术强度（FLOPs/Byte）的计算与假设；
- 本机峰值带宽与峰值算力假设（必须明确是理论值、硬件规格或实测值）；
- 算子的实测性能点与 Roofline 上界的关系；
- 判断每个算子是计算受限、带宽受限还是调度/开销受限；
- 说明理论估算、静态指标和实测运行时性能的区别与不确定性；
- 不能把 Roofline 理论峰值写成实测加速比。

## 6. 推荐推进顺序（小任务清单）

1. **任务 A**：冻结算子库 API、shape/dtype/容差与错误语义；
2. **任务 B**：实现 reference GEMM/Softmax/LayerNorm；
3. **任务 C**：实现 compiler 生成路径并接入正确性测试；
4. **任务 D**：实现手写优化路径（微内核/分块/向量化/归约优化）；
5. **任务 E**：补齐数值稳定性与边界测试；
6. **任务 F**：设计并运行至少 3 组消融实验；
7. **任务 G**：实现 native `benchmark.py`，记录环境、形状与原始样本；
8. **任务 H**：完成 `roofline.md`、`design.md`、`retrospective.md`；
9. **任务 I**：运行 `check --stage 5`，无阻塞后 `unlock --stage 5`。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- reference/compiler/handwritten 在多个 shape 上一致；
- 非方阵、非整除尺寸与尾块正确；
- Softmax 大值/小值/常量输入数值稳定；
- LayerNorm `eps`、常量输入与小方差正确；
- 不同消融配置结果一致；
- 多次运行结果可重复；
- 错误码与非法输入处理符合声明。

### 7.2 反例测试

必须验证以下情况被拒绝或安全处理：

| 反例 | 期望行为 |
|---|---|
| shape 不匹配或 rank 错误 | 返回明确错误，不越界 |
| nullptr 输入/输出 | 返回明确错误 |
| 不支持的 dtype | 拒绝并说明原因 |
| Softmax axis 越界 | 拒绝，不计算错误结果 |
| LayerNorm 非法归一化维度 | 拒绝 |
| 极端输入导致溢出/下溢 | 数值稳定路径不产生非预期 NaN/Inf，或明确记录边界行为 |
| 空张量/零维度 | 按声明语义处理 |
| 编译/手写路径结果超出容差 | 测试失败，不能放行 |
| 某一路径偷偷调用另一路径 | 代码审查/测试发现后修正 |

预期被拒绝的测试应打印 `PASS: rejected ...`，不要打印 `FAILED` 或 traceback。

## 8. 指标与性能证据要求

### 8.1 基准设计

`benchmark.py` 必须真实执行：

- reference、compiler、handwritten 三条路径；
- 至少 3 组消融配置；
- 相同输入、shape、线程数与编译选项；
- 固定随机种子，包含 warm-up 与重复采样；
- 记录原始样本和汇总（中位数/最小值），保留环境信息；
- baseline 定义清晰（reference 或未优化配置），不能被故意放慢；
- 所有输出必须被使用，避免死代码消除。

### 8.2 `benchmark.json` 硬字段

```json
{
  "stage": 5,
  "status": "passed",
  "measurement_mode": "native",
  "correctness": { "all_passed": true },
  "comparison": {
    "best_speedup": 0.0,
    "geomean_speedup": 0.0,
    "threshold_passed": true
  }
}
```

上面的数值只是字段示意，实际值必须由真实运行生成。硬门槛：

- `measurement_mode` 必须是 `native`；
- `best_speedup >= 1.1`；
- `geomean_speedup >= 1.0`；
- 本关**不允许 fallback**。

建议额外记录：

- 各算子、各 shape 的 reference/compiler/handwritten 时间与加速比；
- 各消融配置的耗时与相对 baseline 加速比；
- 数值误差（最大绝对/相对误差）；
- 实测带宽/吞吐估算与 Roofline 假设；
- CPU/编译器/线程数/编译选项等环境信息。

## 9. 证据文件与最小验收要求

| 证据 | 要求 |
|---|---|
| `evidence/stage5/tests.txt` | `unlock` 自动生成；至少 120 字符；覆盖算子库、数值稳定性、编译器/手写一致性；无失败/traceback |
| `evidence/stage5/benchmark.json` | native；`status: "passed"`、`stage: 5`、`correctness.all_passed: true`、`comparison.threshold_passed: true`；`best_speedup >= 1.1`、`geomean_speedup >= 1.0`；禁止 fallback |
| `evidence/stage5/roofline.md` | 至少 500 字符；包含算术强度、硬件假设、实测点、受限类型与不确定性 |
| `evidence/stage5/design.md` | 至少 700 字符；包含算子库 API、微内核、融合策略、消融设计与编译/手写对比 |
| `evidence/stage5/retrospective.md` | 至少 300 字符；记录优化收益、收益递减点、测量噪声与工程取舍 |

所有证据都必须移除模板占位标记。`tests.txt` 不得手写。

## 10. 严格验收与通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 5
```

检查为 `READY` 后：

```bash
python3 tools/gate.py unlock --stage 5
python3 tools/gate.py status
```

`unlock` 会运行 `verify.sh` 与 native `benchmark.py`，生成真实 `tests.txt`
和 `benchmark.json`，并校验所有证据。只有全部通过，Stage 6 才会变为 `ACTIVE`。

## 11. 常见失败模式

- 手写路径与 compiler 路径共享同一实现，无法证明对比有效；
- 只测一个方阵 shape，忽略尾块与非整除尺寸；
- Softmax 直接 `exp(x)` 未减最大值，导致溢出；
- LayerNorm 方差计算未处理 `eps` 或数值不稳定；
- 消融实验没有控制变量，或只改配置名不真实执行；
- baseline 被故意放慢，或三条路径使用不同线程数/编译选项；
- 用理论峰值 FLOPs 或 Roofline 估算冒充实测加速比；
- `roofline.md` 只有公式，没有本机假设、实测点和不确定性；
- `benchmark.json` 使用 fallback 或伪造数值；
- 反例测试日志打印 `FAILED`，导致门禁判定失败。

## 12. 本关禁止事项

- 不要修改公开 ABI、既有函数签名或 Stage 1–4 的接口；
- 不要修改 `questline.json` 的阈值、证据路径或关卡配置；
- 不要手工编辑 `.quest/state.json` 或伪造 `tests.txt`；
- 不要使用 fallback 或静态估算替代本关要求的 native benchmark；
- 不要伪造 CPU/GPU/RVV/SVE2/PTX 性能或硬件规格；
- 不要提前实现 Stage 6 的 Triton/第二后端；
- 不要把编译器路径与手写路径相互调用当作独立实现。

## 13. 给 Stage 6 的接口契约

Stage 5 必须把以下内容冻结并交给 Stage 6：

1. **算子库 API**：GEMM/Softmax/LayerNorm 的签名、shape/dtype/layout 约束；
2. **数值容差**：每个算子的 `rtol`/`atol` 与边界行为；
3. **benchmark harness**：计时、warm-up、采样、baseline 定义与环境记录格式；
4. **Roofline 假设**：算术强度、带宽/算力假设及其适用范围；
5. **手写/编译器对比方法**：后续第二后端必须遵循同一比较方法，不偷换 baseline；
6. **错误语义**：非法输入、溢出、空张量与不支持 dtype 的处理约定。

## 14. 本关通关检查清单

- [ ] Stage 4 已 `COMPLETED`，Stage 5 当前为 `ACTIVE`；
- [ ] 算子库 API 覆盖 GEMM、Softmax、LayerNorm；
- [ ] reference、compiler、handwritten 三条路径均真实可执行；
- [ ] Softmax/LayerNorm 通过数值稳定性与边界测试；
- [ ] 至少 3 组消融实验真实执行并记录数据；
- [ ] native benchmark 满足 `best_speedup >= 1.1`、`geomean_speedup >= 1.0`；
- [ ] `benchmark.json` 字段满足门禁且未使用 fallback；
- [ ] `roofline.md` 包含算术强度、硬件假设、实测点与受限类型；
- [ ] `design.md` 与 `retrospective.md` 已完成并移除模板占位标记；
- [ ] `verify.sh` 与 `benchmark.py` 可在当前主机独立执行；
- [ ] `check --stage 5` 为 READY 后才执行 `unlock --stage 5`。
