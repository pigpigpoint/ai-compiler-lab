# AI Compiler Lab 通关任务书总览

> 本目录是 Stage 1–8 的完整任务设计，不是实现答案。
> 当前状态：**任务书设计 8/8 已完成，工程进度 0/8**。
> Stage 1 为 `ACTIVE`，Stage 2–8 为 `LOCKED`。设计完成不等于实现完成，
> 也不等于已经通过门禁或解锁下一关。

## 1. 游戏规则

这是一条严格顺序解锁的工程闯关路线：

```text
Stage 1 ACTIVE
  └─ 实现、测试、测量、写证据
      └─ python3 tools/gate.py check --stage 1  （READY）
          └─ python3 tools/gate.py unlock --stage 1
              └─ Stage 1 COMPLETED，Stage 2 ACTIVE
```

必须遵守：

1. **可以提前阅读**后续任务书，了解全路线和接口契约；
2. **不能提前实现后续关卡**，也不能跳过前面未完成的关卡；
3. 每关开始前运行 `python3 tools/gate.py status` 和
   `python3 tools/gate.py check --stage <N>`；
4. 只有 `tools/gate.py unlock --stage <N>` 可以改变关卡状态；
5. 不允许手工编辑 `.quest/state.json`、`questline.json` 的阈值或证据路径；
6. 不允许手工伪造 `tests.txt`、`benchmark.json`、`ir_metrics.json`、
   `accuracy.json` 或其他证据；
7. 没有目标硬件、框架依赖或工具链时，只能使用 `questline.json` 明确允许的
   显式 fallback，不能用静态指标冒充运行时加速比。

每关完成后只能按以下顺序推进：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage <N>
python3 tools/gate.py unlock --stage <N>
python3 tools/gate.py status
```

`unlock` 会自动运行该关的真实测试命令，把输出写入该关的 `tests.txt`，再运行
测量命令并校验所有证据。任何阻塞存在时，关卡保持 `ACTIVE`，不会解锁下一关。

## 2. 八关地图

| 关卡 | 任务书 | 核心能力 | 关键证据 | 本关硬门槛 | fallback |
|---|---|---|---|---|---|
| 1 | [stage1.md](stage1.md) | C++/Python 基线、C ABI、cache-blocked GEMM | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` | native，`best_speedup >= 1.1` | 禁止 |
| 2 | [stage2.md](stage2.md) | IR/Dialect 建模、Verifier、导入器、基础 Pass | `tests.txt`、`ir_metrics.json`、`dialect.mlir`、`design.md`、`retrospective.md` | 真实测试通过，`metrics` 非空 | 不适用 |
| 3 | [stage3.md](stage3.md) | 常量折叠、DCE、CSE、布局传播、算子融合 | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` | native，`best_speedup >= 1.05` | 禁止 |
| 4 | [stage4.md](stage4.md) | Legalization、Lowering、Tiling、向量化、Bufferization | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` | 主机可执行时 native，`best_speedup >= 1.0` | 允许但需显式标注 |
| 5 | [stage5.md](stage5.md) | 算子库、编译器/手写对比、消融、Roofline | `tests.txt`、`benchmark.json`、`roofline.md`、`design.md`、`retrospective.md` | native，`best_speedup >= 1.1` | 禁止 |
| 6 | [stage6.md](stage6.md) | Triton/GPU 或 RVV/SVE2/LLVM 第二后端 | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` | 有硬件时 native，`best_speedup >= 1.0` | 允许，无硬件必须显式 fallback |
| 7 | [stage7.md](stage7.md) | PyTorch/ONNX 集成、算子覆盖、INT8 PTQ | `tests.txt`、`accuracy.json`、`benchmark.json`、`design.md`、`retrospective.md` | 真实精度与延迟证据，无硬件不可伪造加速比 | 允许，但必须诚实标注 |
| 8 | [stage8.md](stage8.md) | v1.0、一键入口、CI、架构与求职交付 | `tests.txt`、`benchmark.json`、`architecture.md`、`resume.md`、`retrospective.md` | native，禁止 fallback，`best_speedup >= 1.0` | 禁止 |

精确的交付物、命令、证据路径、最小字符数与阈值以仓库根目录的
`questline.json` 为准；本表只是导航。任何文档都不能替代门禁检查。

## 3. 证据规则速查

### 3.1 Benchmark 证据

`benchmark.json` 至少需要满足：

- `status` 为 `"passed"`；
- `stage` 为本关编号；
- `correctness.all_passed` 为 `true`；
- `comparison.threshold_passed` 为 `true`；
- native 模式：
  - `measurement_mode` 为 `"native"`；
  - `comparison.best_speedup`、`comparison.geomean_speedup` 为数字；
  - `best_speedup >=` 本关阈值，`geomean_speedup >= 1.0`。
- fallback 模式（仅 Stage 4、6、7 允许）：
  - `measurement_mode` 为 `"static"`、`"fallback"` 或 `"unavailable"`；
  - `fallback` 为 `true`；
  - `static_metrics` 是非空对象；
  - `comparison.best_speedup` 与 `comparison.geomean_speedup` 必须为 `null`；
  - 仍然要求 `status: "passed"`、正确的 `stage`、`correctness.all_passed: true`
    和 `comparison.threshold_passed: true`。

静态指标不能写成运行时加速比。QEMU 或模拟器只能用于功能正确性验证，不能
当成目标硬件的实测性能。

### 3.2 JSON 指标证据

- Stage 2：`evidence/stage2/ir_metrics.json` 必须包含 `status: "passed"`、
  `stage: 2` 和非空 `metrics`；
- Stage 7：`evidence/stage7/accuracy.json` 必须包含 `status: "passed"`、
  `stage: 7` 和非空 `accuracy`；
- 所有 JSON 文件不能保留模板占位标记，不能包含伪造或空指标。

### 3.3 测试日志证据

每关的 `tests.txt` 由 `tools/gate.py unlock --stage N` 自动生成，不能手工编辑。
验证脚本必须：

- 以退出码 0 结束；
- 输出清晰的 `PASS` / `passed` 摘要；
- 不输出 `[FAIL]`、`FAILED`、非零退出码、超时或 Python traceback。

反例测试（例如 Verifier 应拒绝非法 IR）应当打印清晰的通过信息，例如
`PASS: rejected invalid matmul shape`，不要打印 `FAILED`，否则会被门禁视为
测试失败。

### 3.4 文档证据

`design.md`、`retrospective.md`、`roofline.md`、`architecture.md`、`resume.md`
必须满足 `questline.json` 中的最小字符数和 Markdown 标题要求，并移除模板占位
标记。它们应基于真实代码、测试和测量结果，不能写成泛泛而谈的教程。

## 4. 阶段之间的接口契约

不让后一关重新猜前一关的语义，是这条路线最重要的工程约束：

| 传递 | 前一关必须冻结的契约 | 下一关必须如何使用 |
|---|---|---|
| Stage 1 → 2 | `gemm_tiled` 的值语义、错误码、行主序布局、参考 oracle | IR 语义求值和后续 lowering 必须能复现同一数学结果与错误行为 |
| Stage 2 → 3 | 类型/形状/布局/属性规则、Verifier、确定性序列化、Pass Manager | 所有图优化只接受合法 IR，变换后仍通过 Verifier |
| Stage 3 → 4 | 融合后 IR、融合 legality 条件、布局与 dtype 约束、语义 golden | Lowering 必须保留融合语义，正确处理尾块、buffer 与 workspace |
| Stage 4 → 5 | 可执行 lowering 入口、tiling/向量化参数、buffer 所有权 | 算子库的 compiler 路径与手写路径共享同一正确性 oracle |
| Stage 5 → 6 | 算子库 API、数值容差、benchmark harness、Roofline 假设 | 第二后端遵循同一算子语义和测量方法，不偷换 baseline |
| Stage 6 → 7 | 后端能力描述、目标约束、fallback 策略、dispatch 接口 | 模型导入与量化按能力路由，无法执行的算子必须显式记录 |
| Stage 7 → 8 | 图导入/覆盖率、INT8 PTQ、模型级正确性、benchmark 入口 | v1.0 一键入口与 CI 复用这些真实路径，不包装未验证能力 |

## 5. 本机环境与诚实路线

当前已确认的本机环境：

- Linux x86_64，AMD Ryzen 9 5900X（AVX2），24 逻辑线程；
- `g++ 13.3.0`、`cmake 3.28.3`、`python3 3.12.3`、`clang/clang++ 18.1.8`；
- Python `numpy`；
- LLVM 18.1.8、`llc`，可查询到 `riscv64`、`aarch64`、`nvptx64` 目标。

当前缺失：

- NVIDIA GPU、CUDA、Triton；
- PyTorch、ONNX、ONNX Runtime；
- 完整 MLIR 工具链或 MLIR Python 包；
- QEMU、RISC-V/AArch64 交叉工具链与 sysroot。

因此必须遵守：

- Stage 1、2、3、5、8 的核心验收必须基于真实、可执行的证据；
- Stage 4 优先保留主机可执行 lowering，目标相关静态代码生成可以使用显式
  fallback；
- Stage 6、7 在缺少目标硬件或框架依赖时使用显式 fallback，并把静态指标
  与运行时性能严格区分；
- `llc` 能生成某个目标的汇编/IR，只证明静态代码生成可用，不证明能在该
  硬件上运行或达到相应性能；
- 本项目不编造此芯科技官方 JD、岗位原文或硬件性能数据，岗位能力映射仅是
  通用能力拆解，投递时以官方最新 JD 为准。

## 6. 每关的统一学习循环

建议每个关卡都按以下循环推进，避免“先写代码、最后补文档”：

1. **读任务书**：确认目标、接口、证据和禁止事项；
2. **冻结契约**：先在 `design.md` 或笔记中写清楚输入输出、边界、错误、
   测量方法和失败路径；
3. **最小正确实现**：先让正例和反例全部通过；
4. **工程化**：补齐回归测试、脚本、错误处理和可复现参数；
5. **测量与实验**：用真实脚本生成 JSON，记录环境、形状和原始样本；
6. **复盘**：解释数据、限制、失败实验和给下一关的接口；
7. **过门禁**：`check` 无阻塞后再 `unlock`，不跳关。

每关小任务只是学习清单，不是独立状态机；真正决定是否能进入下一关的只有
`tools/gate.py`。

## 7. 建议节奏

| 关卡 | 建议投入 | 重点 |
|---|---|---|
| Stage 1 | 3–5 个有效学习日 | C++/Python 工程、边界测试、cache-blocked GEMM |
| Stage 2 | 1–2 周 | IR/Dialect、Verifier、导入器、基础 Pass |
| Stage 3 | 1–2 周 | 数据流优化、融合合法性、真实性能对比 |
| Stage 4 | 1–2 周 | Lowering、tiling、向量化、buffer/workspace |
| Stage 5 | 1–2 周 | 微内核、数值稳定、消融、Roofline |
| Stage 6 | 1–2 周 | Triton/GPU 或 LLVM 目标代码与静态验证 |
| Stage 7 | 1–2 周 | 框架图导入、覆盖率、INT8 PTQ、精度评估 |
| Stage 8 | 约 1 周 | 一键入口、CI、架构文档、项目故事与简历 |

时间仅用于安排业余学习节奏，不能代替每关的真实测试和证据。

## 8. 开始学习

当前唯一可执行关卡是 Stage 1：

1. 阅读 [stage1.md](stage1.md)；
2. 运行 `python3 tools/gate.py status`；
3. 完成 Stage 1 的实现、测试、benchmark、设计说明和复盘；
4. 运行 `python3 tools/gate.py check --stage 1`；
5. 无阻塞后运行 `python3 tools/gate.py unlock --stage 1`。

在 Stage 1 变成 `COMPLETED` 之前，不要实现 Stage 2–8，也不要尝试提前
`unlock`。
