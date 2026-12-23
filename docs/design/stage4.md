# Stage 4 任务书：Lowering、Tiling、向量化、Bufferization 与内存规划

> 这是第四关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 3 为 `COMPLETED` 后，Stage 4 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 4 |
| slug | `lowering-tiling-vectorization` |
| 主题 | Legalization、Conversion、Tiling、向量化、Bufferization 与调度实验 |
| 前置 | Stage 3 `COMPLETED` |
| 建议投入 | 1–2 周（业余时间） |
| 测量方式 | 主机真实执行优先，`measurement_mode: "native"`；无目标硬件时允许显式 fallback |
| 硬阈值 | native 时 `best_speedup >= 1.0`，`geomean_speedup >= 1.0` |
| fallback | 允许，但必须显式标注且加速比为 `null` |
| 硬证据 | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` |
| 解锁条件 | `check --stage 4` 为 READY，且 `unlock --stage 4` 全部通过 |

本关的核心不是“多写几个循环”，而是把 Stage 3 的融合后 IR 以**可检查、
可验证、可复现**的方式 Lower 到低层表示。Lowering 后的每个变换都必须有
明确的合法性条件、正确性 oracle 和资源/性能证据。

## 1. 关卡目标与岗位能力意义

把高层图编译器推进为真正的后端入口：

- 实现从自定义 AI Dialect/IR 到低层表示（低级 IR、LLVM IR 或目标代码）
  的 Conversion/Lowering 路径；
- 用 Legalization 与 Conversion Pattern 处理不支持的操作、类型和布局；
- 实现可配置的 Tiling、循环顺序和调度实验；
- 实现向量化/SIMD 路径，清晰处理对齐、尾块和掩码边界；
- 实现 Bufferization 与 workspace 生命周期管理；
- 在有可执行主机后端时给出真实性能数据；在缺少目标硬件时给出诚实的
  静态代码生成指标。

对应 AI 编译器岗位的常见能力：Legalization、Conversion Pattern、循环变换、
向量化、Bufferization、内存规划、指令调度、代码生成与资源分析。

## 2. 前置依赖与严格顺序

开始前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 3
```

要求：

- Stage 3 必须为 `COMPLETED`，Stage 4 必须为 `ACTIVE`；
- 复用 Stage 3 冻结的融合 IR、融合 legality、布局/dtype 约束与 golden；
- 复用 Stage 2 的 Verifier 与 Stage 3 的 Pass 不变量；
- 不修改 Stage 1/2/3 的公开 ABI、既有测试与已有证据；
- 不修改 `questline.json` 或 `.quest/state.json`；
- 不提前实现 Stage 5 的算子库、消融或 Roofline。

本关必须保留至少一条“主机可执行”路径：Lowering 产生的低层表示或生成代码
必须能在当前 x86_64 主机上运行，并和 Stage 3 的 golden 对比。若只做静态
代码生成而不执行，应明确作为补充证据，而不是替代主机正确性验证。

## 3. 本关知识点清单

- Legalization：类型、操作、布局的合法化；
- Conversion Pattern：模式匹配、重写、类型转换与 `ConversionTarget` 思维；
- Tiling：分块维度、tile 大小、循环顺序、尾块处理；
- 调度实验：循环交换、双缓冲、软件流水线与数据复用；
- Vectorization / SIMD：向量宽度、对齐、mask、尾块、标量回退；
- Bufferization：value 语义到 buffer 语义、别名、生命周期与拷贝消除；
- Workspace 规划：临时 buffer 大小、对齐、复用与释放；
- 代码质量指标：生成指令数、向量指令占比、寄存器/栈使用、静态代码大小；
- 正确性 oracle：Lowering 前后语义等价、边界与尾块一致。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `mlir/` 或既有 IR 模块：低层表示、legalization、conversion pattern、tiling、
  vectorization、bufferization；
- `runtime/`：主机可执行后端、buffer/workspace 分配与释放、正确性调用桥；
- `tests/` 或 `tests/stage4/`：Lowering 正反例、尾块、对齐、workspace 测试；
- `stages/stage4/verify.sh`：本关验证入口；
- `stages/stage4/benchmark.py`：真实测量或显式 fallback 报告入口；
- `evidence/stage4/`：只放本关证据，不覆盖其他关卡。

约束：

- 不修改 `include/ai_compiler_lab/` 的既有公开 ABI 与函数签名；
- 不改变 Stage 1 的 `gemm_tiled` / `gemm_naive` 行为；
- 不破坏 Stage 2 Verifier 与 Stage 3 融合语义；
- 降级或转换失败时必须返回明确错误，不能静默产生错误代码。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage4/verify.sh
python3 stages/stage4/benchmark.py --quick --quiet --output evidence/stage4/benchmark.json
```

因此：

- `verify.sh` 必须可从仓库根目录执行，以退出码 0 结束，并输出清晰 PASS 摘要；
- `benchmark.py` 必须支持 `--quick`、`--quiet`、`--output <path>`；
- 不依赖 GPU、Triton、MLIR 或网络；必须能在当前环境运行；
- `benchmark.py` 必须根据本机实际条件选择 native 或显式 fallback，并写出
  与模式一致的 JSON；
- 脚本不能修改 `.quest/state.json`，不能自动调用 `unlock`。

## 5. 必须完成的交付物

### 5.1 Lowering 路径

必须提供一条可检查的 Lowering 路径，至少覆盖 Stage 3 的融合后 IR：

- 输入：通过 Verifier 的融合 IR（至少包含 `matmul + bias + relu` 或等价
  融合算子）；
- 中间：低层 IR 或目标表示，包含显式循环、tile、向量操作与 buffer 访问；
- 输出：可在主机执行的代码，或可静态检查的 LLVM IR/目标汇编；
- 必须能输出 lowering 前后的 IR/文本证据，并在测试中保存或打印关键片段；
- 如果声称使用 MLIR/LLVM，必须真实使用对应工具或库；否则明确标注为
  自定义低层表示，不得冒充 MLIR。

### 5.2 Legalization 与 Conversion Pattern

至少实现并测试：

- 不支持操作的合法化或明确拒绝；
- dtype 转换（例如高精度到支持的计算类型）的合法性检查；
- 布局转换的显式插入或拒绝；
- `matmul` 形状/步长/尾块约束检查；
- 广播与 bias 的合法化；
- 转换失败时的错误信息与定位。

每个 Conversion Pattern 必须在 `design.md` 中说明匹配条件、重写结果、
前置/后置不变量。

### 5.3 Tiling 与调度实验

至少完成一个真实调度实验，并提供量化对比：

- 可配置的 tile 大小（至少对比两组，例如 `32` 与 `64`，或等价配置）；
- 循环顺序对比（例如 `i/j/k` 与 `i/k/j`）；
- 可选的双缓冲/预取实验；
- 记录每个配置的正确性、耗时或静态指标；
- 尾块/非整除尺寸必须纳入实验，不能只测整除 shape。

调度实验必须真实执行对应配置，不能把同一结果复制给不同配置。

### 5.4 向量化 / SIMD

至少实现并验证一种向量化路径：

- 明确向量宽度与目标 ISA（例如主机 AVX2 或标量回退）；
- 处理对齐与非对齐地址；
- 处理尾块与 mask，保证不越界；
- 提供标量 vs 向量路径的正确性对比与（可用时）性能对比；
- 若目标 ISA 不可用，明确回退到合法实现，不能伪造向量指令。

### 5.5 Bufferization 与 workspace

必须覆盖：

- value 语义到 buffer 语义的转换；
- 输入/输出/临时 buffer 的所有权与生命周期；
- workspace 大小计算、对齐要求与释放；
- 多个形状/多次调用下的 workspace 复用安全；
- 越界、未初始化、重复释放或泄漏的检测路径。

### 5.6 正确性 oracle

- 复用 Stage 3 的固定输入与 golden 结果；
- 在 Lowering 后执行，与 golden 在声明容差内比较；
- 至少覆盖方阵、非方阵、非整除尺寸、尾块、极小尺寸；
- 检查 NaN/Inf、越界、未初始化输出；
- Lowering 前后结果不一致时必须失败并定位到具体阶段。

## 6. 推荐推进顺序（小任务清单）

1. **任务 A**：冻结 Lowering 输入 IR 契约与目标低层表示；
2. **任务 B**：实现 Conversion Target 与输入/类型/布局 legalization；
3. **任务 C**：实现 `matmul`/融合算子的 tiling 与循环结构；
4. **任务 D**：实现向量化与尾块/mask 处理；
5. **任务 E**：实现 Bufferization 与 workspace 生命周期；
6. **任务 F**：完成调度实验（tile/循环顺序/双缓冲）；
7. **任务 G**：接入主机执行并跑通 Stage 3 golden 对比；
8. **任务 H**：实现 `benchmark.py`（native 或显式 fallback）与 `verify.sh`；
9. **任务 I**：填写 `design.md`、`retrospective.md`，运行 `check` / `unlock`。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- 融合 IR 成功 Lower 到低层表示，中间 IR 合法；
- Lowering 后结果与 Stage 3 golden 一致；
- 多组 tile 配置结果一致；
- 向量化路径与标量路径结果一致；
- 对齐与非对齐 buffer 均正确；
- 尾块与非整除尺寸不越界；
- workspace 分配/复用/释放无泄漏；
- 多次调用结果可重复；
- lowering 前后 IR 证据可检查。

### 7.2 反例测试

必须验证以下情况被拒绝或安全处理：

| 反例 | 期望行为 |
|---|---|
| 不支持的操作类型 | Legalization 失败并给出明确原因 |
| 不合法 dtype/布局组合 | 拒绝或插入合法转换 |
| tile 大小为 0 或超过限制 | 拒绝配置，不能除零或越界 |
| 对齐要求无法满足 | 选择安全回退或明确报错 |
| 尾块超出边界 | 正确裁剪，不越界访问 |
| workspace 大小不足 | 报错或安全扩容 |
| 输入/输出 buffer 非法别名 | 拒绝或插入安全拷贝 |
| Lowering 后结果超出容差 | 测试失败，不能放行 |
| 生成代码含非法指令/未定义行为 | 测试失败并定位 |

预期被拒绝的测试应打印 `PASS: rejected ...`，不要打印 `FAILED` 或 traceback。

## 8. 指标与性能证据要求

### 8.1 测量模式选择

本关允许两种模式：

**native（优先）**：

- 在当前主机真实执行 Lowering 生成的实现；
- 对比同一输入、同一语义的 baseline 与优化配置；
- 记录环境、tile/向量化配置、shape、样本数与中位数/最小值；
- 要求 `best_speedup >= 1.0` 且 `geomean_speedup >= 1.0`。

**显式 fallback（仅当缺少目标硬件/工具链时）**：

- `measurement_mode` 必须是 `"static"`、`"fallback"` 或 `"unavailable"`；
- `fallback` 必须为 `true`；
- `static_metrics` 必须是非空对象（例如生成指令数、向量指令占比、代码大小、
  静态访存次数等）；
- `comparison.best_speedup` 与 `comparison.geomean_speedup` 必须为 `null`；
- 仍然要求 `status: "passed"`、`stage: 4`、`correctness.all_passed: true`、
  `comparison.threshold_passed: true`；
- 不能把静态指标写成运行时加速比，不能用 QEMU/模拟器冒充目标硬件实测。

### 8.2 `benchmark.json` 硬字段

native 模式示意：

```json
{
  "stage": 4,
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
  "stage": 4,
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
    "generated_instructions": 0,
    "vector_instruction_ratio": 0.0
  }
}
```

上面的数值只是字段示意，实际值必须由真实运行或真实静态分析生成。

建议额外记录：

- CPU/编译器/工具链版本、编译选项、线程数；
- 各 tile/循环顺序配置的耗时与正确性；
- 向量化覆盖率、尾块处理路径；
- workspace 峰值字节数与对齐；
- lowering 前后 IR 的节点数/指令数对比。

## 9. 证据文件与最小验收要求

| 证据 | 要求 |
|---|---|
| `evidence/stage4/tests.txt` | `unlock` 自动生成；至少 120 字符；覆盖 legalization、tiling、向量化、bufferization、workspace 与生成代码检查；无失败/traceback |
| `evidence/stage4/benchmark.json` | native 或显式 fallback；字段满足门禁；native 时 `best_speedup >= 1.0`、`geomean_speedup >= 1.0`；fallback 时加速比为 `null` 且 `static_metrics` 非空 |
| `evidence/stage4/design.md` | 至少 700 字符；说明 Lowering 规则、内存规划、tiling/向量化参数、目标硬件与 fallback 策略 |
| `evidence/stage4/retrospective.md` | 至少 300 字符；记录 Lowering 复杂度、性能拐点、失败案例与目标硬件下一步 |

所有证据都必须移除模板占位标记。`tests.txt` 不得手写。

## 10. 严格验收与通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 4
```

检查为 `READY` 后：

```bash
python3 tools/gate.py unlock --stage 4
python3 tools/gate.py status
```

`unlock` 会运行 `verify.sh` 与测量命令，生成真实 `tests.txt` 和
`benchmark.json`，并校验所有证据。只有全部通过，Stage 5 才会变为 `ACTIVE`。

## 11. 常见失败模式

- 只输出 lowering 文本，没有可执行路径或正确性验证；
- 把自定义 IR 写成 MLIR，但并未使用 MLIR；
- Lowering 后没有与 Stage 3 golden 对比；
- tile 大小写死且只测整除尺寸；
- 向量化忽略对齐、mask 或尾块，造成越界读；
- Bufferization 复制语义错误或 workspace 泄漏；
- 调度实验只改参数名，没有真实执行不同配置；
- 用静态指令数冒充运行时加速比；
- fallback 报告缺少 `fallback: true`、`static_metrics` 或把加速比写 0 而不是 `null`；
- 反例测试日志打印 `FAILED`，导致门禁判定失败。

## 12. 本关禁止事项

- 不要修改公开 ABI、既有函数签名或 Stage 1/2/3 的接口；
- 不要修改 `questline.json` 的阈值、证据路径或关卡配置；
- 不要手工编辑 `.quest/state.json` 或伪造 `tests.txt`；
- 不要伪造 GPU/RVV/SVE2/PTX 或目标硬件性能；
- 不要把 `llc` 生成的汇编当作目标硬件实测性能；
- 不要提前实现 Stage 5 的算子库、消融或 Roofline；
- 不要跳过 Stage 3 golden 直接声称 Lowering 正确。

## 13. 给 Stage 5 的接口契约

Stage 4 必须把以下内容冻结并交给 Stage 5：

1. **可执行 lowering 入口**：输入 IR、配置参数、输出缓冲与错误返回；
2. **tiling/向量化参数**：可配置项的合法范围、默认值与约束；
3. **buffer 所有权**：输入/输出/workspace 的分配方、释放方与别名规则；
4. **正确性 oracle**：固定输入、容差与与 Stage 3 golden 的关系；
5. **性能测量方法**：warm-up、重复次数、baseline 定义与环境记录格式；
6. **静态指标格式**：无目标硬件时如何报告代码质量指标，且不得混淆为加速比。

## 14. 本关通关检查清单

- [ ] Stage 3 已 `COMPLETED`，Stage 4 当前为 `ACTIVE`；
- [ ] Lowering 路径可从融合 IR 生成低层表示/可执行代码；
- [ ] Legalization 与 Conversion Pattern 有正反例测试；
- [ ] 至少完成一组 tiling/循环顺序/双缓冲调度实验；
- [ ] 向量化路径处理对齐、mask 与尾块；
- [ ] Bufferization 与 workspace 生命周期正确且可验证；
- [ ] Lowering 后结果与 Stage 3 golden 一致；
- [ ] `benchmark.json` 满足 native 或显式 fallback 规则；
- [ ] `design.md` 与 `retrospective.md` 已完成并移除模板占位标记；
- [ ] `verify.sh` 与 `benchmark.py` 可在当前主机独立执行；
- [ ] `check --stage 4` 为 READY 后才执行 `unlock --stage 4`。
