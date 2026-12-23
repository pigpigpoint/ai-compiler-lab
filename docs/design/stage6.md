# Stage 6 任务书：Triton/GPU 或第二硬件后端

> 这是第六关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 5 为 `COMPLETED` 后，Stage 6 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 6 |
| slug | `second-backend-triton-or-target` |
| 主题 | Triton/GPU 或 RVV/SVE2/LLVM 第二后端、目标相关 Lowering 与代码生成 |
| 前置 | Stage 5 `COMPLETED` |
| 建议投入 | 1–2 周（业余时间） |
| 测量方式 | 有目标硬件时 `measurement_mode: "native"`；无硬件时显式 fallback |
| 硬阈值 | 有硬件时 native `best_speedup >= 1.0`，`geomean_speedup >= 1.0` |
| fallback | 允许，但无硬件时必须显式标注且加速比为 `null` |
| 硬证据 | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` |
| 解锁条件 | `check --stage 6` 为 READY，且 `unlock --stage 6` 全部通过 |

本关的关键词是**诚实**：`llc` 能静态生成某个目标的汇编，只证明代码生成
路径可用，不证明代码能在该硬件上执行，更不证明能达到任何性能数字。

## 1. 关卡目标与岗位能力意义

把单后端编译器扩展为多后端编译器，并建立目标抽象与能力描述：

- 在 Triton/GPU 或第二目标后端（RVV/SVE2/LLVM 目标）中任选一条路线；
- 实现 MatMul 与至少一个融合算子（Softmax 或 LayerNorm）的第二后端路径；
- 有真实硬件时完成 autotune/调度与真实性能对比；
- 无真实硬件时完成静态代码生成、IR/汇编分析与正确性验证；
- 把后端差异、目标约束与 fallback 策略文档化，为 Stage 7 的图路由提供接口。

对应 AI 编译器岗位的常见能力：Triton kernel 与 autotune、目标相关
Lowering、RVV/SVE2/NVPTX 目标差异、IR/PTX/Assembly 分析、无硬件环境的
合法 fallback 与静态验证。

## 2. 前置依赖与严格顺序

开始前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 5
```

要求：

- Stage 5 必须为 `COMPLETED`，Stage 6 必须为 `ACTIVE`；
- 复用 Stage 5 的算子库 API、数值容差、benchmark harness 与 Roofline 假设；
- 复用 Stage 4 的 lowering 入口与正确性 oracle；
- 不修改 Stage 1–5 已有公开 ABI、既有测试和证据；
- 不修改 `questline.json` 或 `.quest/state.json`；
- 不提前实现 Stage 7 的框架集成或 INT8 量化。

## 3. 本关知识点清单

### 3.1 路线 A：Triton / GPU

- Triton kernel 编程模型、program/block/tile 抽象；
- MatMul 的分块、共享内存/L2 复用与 warp 调度；
- Softmax/LayerNorm 融合与归约；
- autotune 配置空间、搜索策略与结果缓存；
- PTX/TTIR/LLVM IR/汇编分析；
- 有 GPU 时的真实计时与无 GPU 时的静态验证。

### 3.2 路线 B：第二目标后端

- 目标相关 Lowering（RVV、Arm SVE2、NVPTX 或其他 LLVM target）；
- 目标特性、向量长度、ABI、对齐与代码生成约束；
- 使用 `llc`/LLVM 工具生成目标汇编或目标文件；
- 汇编/反汇编分析与静态指标（指令数、向量指令比例、代码大小等）；
- 交叉编译、静态检查与无目标硬件时的边界。

### 3.3 通用

- 后端能力描述与算子 dispatch；
- 目标不支持时的 fallback 策略；
- 静态指标与运行时性能的严格区分；
- 共享 IR 契约与后端差异记录。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `kernels/` 或 `backend/<target>/`：第二后端 kernel 或目标相关 lowering；
- `mlir/`：共享 IR 契约与目标相关转换；
- `runtime/`：后端 dispatch、可用性检测与 fallback 路由；
- `tests/` 或 `tests/stage6/`：第二后端正确性、代码生成与 fallback 测试；
- `stages/stage6/verify.sh`：本关验证入口；
- `stages/stage6/benchmark.py`：真实性能或显式 fallback 报告入口；
- `evidence/stage6/`：只放本关证据，不覆盖其他关卡。

约束：

- 不修改 Stage 5 的算子库公开 API 与既有容差；
- 不改变主机后端的已有行为；
- 后端不可用或算子不支持时必须显式返回 `unavailable`/fallback 原因；
- 不得把主机路径的输出冒充第二后端输出；
- 若声称使用 Triton，必须真实使用 Triton；若本机未安装 Triton，应明确
  选择第二目标后端路线或记录为不可用，不能伪造 Triton 结果。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage6/verify.sh
python3 stages/stage6/benchmark.py --quick --quiet --output evidence/stage6/benchmark.json
```

因此：

- `verify.sh` 必须可从仓库根目录执行，以退出码 0 结束，并输出清晰 PASS 摘要；
- `benchmark.py` 必须支持 `--quick`、`--quiet`、`--output <path>`；
- 脚本必须检测目标硬件/工具链是否真实存在，再选择 native 或显式 fallback；
- 不依赖网络下载模型或工具链；
- 脚本不能修改 `.quest/state.json`，不能自动调用 `unlock`。

## 5. 必须完成的交付物

### 5.1 路线选择与目标记录

必须明确选择并记录：

- 选择 Triton/GPU 或第二目标后端；
- 目标架构、工具链版本与可用性检测方法；
- 本机是否存在可执行目标硬件；
- 因此采用的验证模式（native 或显式 fallback）。

### 5.2 第二后端算子路径

至少覆盖：

1. **MatMul**；
2. **融合 Softmax 或 LayerNorm**（至少一个）。

要求：

- 与 Stage 5 的算子语义和数值容差一致；
- 有后端可用时真实执行并对比；
- 后端不可用时至少完成静态代码生成与 IR/汇编检查；
- 记录与主机后端共享的 IR 契约及目标差异。

### 5.3 autotune / 调度（有硬件时）

若本机有可用 GPU 或目标硬件：

- 实现 Triton autotune 或等价配置搜索；
- 记录搜索空间、最优配置与缓存策略；
- 做真实性能对比，baseline 与优化配置条件一致；
- 分析 IR/PTX/汇编，解释关键指令与瓶颈。

若无硬件：

- 明确说明未执行 autotune；
- 可以给出配置空间设计与静态分析，但不得报告“autotune 加速比”。

### 5.4 IR / PTX / Assembly 分析

必须提供可检查的中间产物或分析证据：

- 生成的 IR/LLVM IR/PTX/汇编片段（或路径与摘录）；
- 关键循环、向量指令、访存模式的分析；
- 静态指标（指令数、向量指令占比、代码大小、寄存器/栈使用等）；
- 明确区分“静态代码生成成功”与“目标硬件实测性能”。

### 5.5 Fallback 策略

必须测试并记录：

- 目标不可用时的检测与降级路径；
- 不支持的算子如何返回原因并路由回主机路径；
- fallback 时 `benchmark.json` 的字段必须严格符合门禁；
- 不能用静态指标或模拟器结果冒充运行时加速比。

## 6. 推荐推进顺序（小任务清单）

1. **任务 A**：选择路线并完成目标硬件/工具链可用性检测；
2. **任务 B**：冻结共享 IR 契约与后端能力描述；
3. **任务 C**：实现 MatMul 第二后端路径；
4. **任务 D**：实现融合 Softmax 或 LayerNorm 第二后端路径；
5. **任务 E**：补充 IR/PTX/Assembly 分析与静态指标；
6. **任务 F**：有硬件时实现 autotune/调度与真实对比；
7. **任务 G**：实现 fallback 检测与路由测试；
8. **任务 H**：实现 `verify.sh` 与 `benchmark.py`（native 或显式 fallback）；
9. **任务 I**：填写 `design.md`、`retrospective.md`，运行 `check` / `unlock`。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- MatMul 第二后端路径与 Stage 5 oracle 一致（有硬件时）；
- 融合 Softmax/LayerNorm 数值正确且稳定；
- 共享 IR 契约在后端转换前后可检查；
- 代码生成成功且产物存在、可解析；
- 无硬件时 fallback 报告字段完整且诚实；
- 有硬件时真实 benchmark 成功且输出被使用；
- dispatch 能按能力选择正确后端。

### 7.2 反例测试

必须验证以下情况被拒绝或安全处理：

| 反例 | 期望行为 |
|---|---|
| 目标硬件不可用 | 检测为 unavailable，走显式 fallback |
| 工具链缺失 | 明确报错或 fallback，不伪造代码生成结果 |
| 不支持的算子/dtype | 返回不支持原因并路由 fallback |
| 非法 shape/越界配置 | 拒绝，不生成错误代码 |
| 无硬件却声称 native 加速比 | 门禁阻断，报告必须改为 fallback |
| fallback 报告写 0 或非空加速比 | 门禁阻断，必须为 `null` |
| 把 `llc` 生成汇编等同于目标硬件实测 | 文档/测试中明确纠正 |
| 第二后端结果与 oracle 超差 | 测试失败，不能放行 |

预期被拒绝的测试应打印 `PASS: rejected ...`，不要打印 `FAILED` 或 traceback。

## 8. 指标与性能证据要求

### 8.1 两种合法模式

**native（有真实目标硬件时）**：

- 在目标硬件真实执行；
- 与 Stage 5 的 baseline 保持同一比较方法；
- 要求 `best_speedup >= 1.0`、`geomean_speedup >= 1.0`；
- 记录设备、驱动、工具链、形状、样本与中位数/最小值。

**显式 fallback（无目标硬件时）**：

- `measurement_mode` 必须是 `"static"`、`"fallback"` 或 `"unavailable"`；
- `fallback` 必须为 `true`；
- `static_metrics` 必须是非空对象；
- `comparison.best_speedup` 与 `comparison.geomean_speedup` 必须为 `null`；
- 仍然要求 `status: "passed"`、`stage: 6`、`correctness.all_passed: true`、
  `comparison.threshold_passed: true`。

### 8.2 `benchmark.json` 硬字段

native 模式示意：

```json
{
  "stage": 6,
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

fallback 模式示意：

```json
{
  "stage": 6,
  "status": "passed",
  "measurement_mode": "static",
  "fallback": true,
  "correctness": { "all_passed": true },
  "comparison": {
    "best_speedup": null,
    "geomean_speedup": null,
    "threshold_passed": true
  },
  "static_metrics": {
    "target": "riscv64",
    "generated_instruction_count": 0,
    "vector_instruction_ratio": 0.0
  }
}
```

上面的数值只是字段示意，实际值必须由真实代码生成/分析生成。

## 9. 证据文件与最小验收要求

| 证据 | 要求 |
|---|---|
| `evidence/stage6/tests.txt` | `unlock` 自动生成；至少 120 字符；覆盖第二后端正确性、代码生成与 fallback 验证；无失败/traceback |
| `evidence/stage6/benchmark.json` | native 或显式 fallback；字段满足门禁；无硬件时加速比为 `null` 且 `static_metrics` 非空 |
| `evidence/stage6/design.md` | 至少 700 字符；说明目标硬件、Triton/LLVM 路径、autotune/调度设计、IR/PTX/Assembly 分析 |
| `evidence/stage6/retrospective.md` | 至少 300 字符；记录目标差异、工具链限制、无硬件时的边界与诚实性复盘 |

所有证据都必须移除模板占位标记。`tests.txt` 不得手写。

## 10. 严格验收与通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 6
```

检查为 `READY` 后：

```bash
python3 tools/gate.py unlock --stage 6
python3 tools/gate.py status
```

`unlock` 会运行 `verify.sh` 与测量命令，生成真实 `tests.txt` 和
`benchmark.json`，并校验所有证据。只有全部通过，Stage 7 才会变为 `ACTIVE`。

## 11. 常见失败模式

- 本机没有 GPU/Triton，却声称完成 Triton autotune；
- 用 `llc` 生成 riscv64/aarch64/nvptx64 汇编后，报告“目标硬件实测加速”；
- 第二后端实际只是调用主机实现，未证明独立代码生成；
- fallback 报告缺少 `fallback: true`、`static_metrics`，或把加速比写成 0；
- 用 QEMU/模拟器性能冒充目标硬件实测；
- 只生成代码，不做任何 IR/汇编分析或正确性检查；
- 不记录目标工具链版本与能力限制；
- 不实现 dispatch/fallback，Stage 7 无法按能力路由；
- 反例测试日志打印 `FAILED`，导致门禁判定失败。

## 12. 本关禁止事项

- 不要修改公开 ABI、既有函数签名或 Stage 1–5 的接口；
- 不要修改 `questline.json` 的阈值、证据路径或关卡配置；
- 不要手工编辑 `.quest/state.json` 或伪造 `tests.txt`；
- 不要伪造 GPU、RVV、SVE2、PTX 或目标硬件性能；
- 不要把静态代码生成等同于目标硬件可执行或达到性能；
- 不要提前实现 Stage 7 的框架集成或 INT8 量化；
- 不要在未安装 Triton 时声称完成 Triton 路径。

## 13. 给 Stage 7 的接口契约

Stage 6 必须把以下内容冻结并交给 Stage 7：

1. **后端能力描述**：支持的目标、算子、dtype、shape/布局约束；
2. **可用性检测**：如何判断目标硬件/工具链是否可用；
3. **dispatch 接口**：按能力选择后端、记录选择原因；
4. **fallback 策略**：不支持算子如何路由、如何记录原因与覆盖率；
5. **图集成契约**：Stage 7 的图导入与量化结果如何映射到后端算子；
6. **测量契约**：native 与 fallback 两种报告格式，禁止混淆静态指标与实测加速。

## 14. 本关通关检查清单

- [ ] Stage 5 已 `COMPLETED`，Stage 6 当前为 `ACTIVE`；
- [ ] 已明确选择 Triton/GPU 或第二目标后端，并记录目标与工具链；
- [ ] MatMul 与融合 Softmax/LayerNorm 第二后端路径已实现或静态验证；
- [ ] 有硬件时完成 autotune/调度并给出真实性能对比；
- [ ] 无硬件时完成静态代码生成与 IR/PTX/Assembly 分析；
- [ ] 实现了可测试的可用性检测、dispatch 与 fallback 路径；
- [ ] `benchmark.json` 满足 native 或显式 fallback 规则；
- [ ] `design.md` 与 `retrospective.md` 已完成并移除模板占位标记；
- [ ] `verify.sh` 与 `benchmark.py` 可在当前主机独立执行；
- [ ] `check --stage 6` 为 READY 后才执行 `unlock --stage 6`。
