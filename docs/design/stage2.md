# Stage 2 任务书：图 IR、自定义 Dialect、Verifier 与基础 Pass

> 这是第二关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 1 为 `COMPLETED` 后，Stage 2 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 2 |
| slug | `ir-mlir-frontend` |
| 主题 | 图 IR、Dialect/等价 IR、类型系统、Verifier、导入器、基础 Pass |
| 前置 | Stage 1 `COMPLETED` |
| 建议投入 | 1–2 周（业余时间） |
| 测量方式 | 真实 IR 指标；本关没有运行时性能 benchmark |
| 硬证据 | `tests.txt`、`ir_metrics.json`、`dialect.mlir`、`design.md`、`retrospective.md` |
| 解锁条件 | `check --stage 2` 为 READY，且 `unlock --stage 2` 全部通过 |

本关没有 `allow_fallback` 性能项，但 `ir_metrics.json` 中的指标必须是真实
统计结果，不能因为缺少 MLIR 就伪造“MLIR 指标”。

## 1. 关卡目标与岗位能力意义

把 Stage 1 的裸算子工程提升为一个可验证的 AI 图前端：

- 定义清晰的 IR 类型系统和操作语义；
- 用 Verifier 在编译早期拒绝非法图；
- 用导入器把文本 IR 解析为内存表示；
- 用基础 Pass 展示“合法性保持”的编译变换；
- 为 Stage 3 的图优化和 Stage 4 的 Lowering 冻结稳定接口。

对应 AI 编译器岗位的常见能力：SSA/IR 建模、Dialect 与 Operation 设计、
类型与形状推导、Verifier、Parser/Importer、Pass Pipeline、IR 回归测试。

**诚实边界**：本机目前没有可用的完整 MLIR 工具链。你可以选择：

1. 自己安装并真实使用 MLIR，使用 MLIR API 构建 Dialect、Verifier、Pass；
2. 使用自定义教学 IR，并在 `design.md` 和 `dialect.mlir` 中明确写明它不是
   MLIR，只是语义等价的编译器 IR 练习。

不能在没有使用 MLIR 的情况下声称“实现了 MLIR Dialect”。门禁要求的文件名
仍为 `evidence/stage2/dialect.mlir`；如果使用自定义 IR，建议第一行明确写：

```text
// custom teaching IR, not MLIR
```

## 2. 前置依赖与严格顺序

开始本关前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 1
```

要求：

- Stage 1 必须是 `COMPLETED`，Stage 2 必须是 `ACTIVE`；
- 复用 Stage 1 的行主序矩阵语义、错误处理和 `gemm_naive` 参考含义；
- 不修改既有公开 C++/C ABI 函数签名；
- 不修改 `questline.json`、`.quest/state.json` 或 `evidence/stage1/`；
- 不提前实现 Stage 3 的融合、Stage 4 的 lowering 或后续后端。

如果 Stage 2 仍是 `LOCKED`，先完成 Stage 1 的 `check` 与 `unlock`，不要绕过。

## 3. 本关知识点清单

### 3.1 IR 与类型系统

- Module / Function / Block / Value / Operation 的基本关系；
- SSA 值定义与使用；
- Tensor 类型：`rank`、静态 `shape`、`dtype`、`layout`；
- 操作属性（attribute）与操作数（operand）的区别；
- 输出类型/形状推导与错误传播。

### 3.2 算子语义

至少覆盖：

- `matmul`
- `add`
- `relu`
- `softmax`
- `conv2d`
- `constant`
- `return`（或等价的图输出节点）

推荐先支持 `f32`，如支持 `f64`/`i32`/`i8`，必须把 dtype 规则写清楚。

### 3.3 编译前端

- 文本 IR 的语法与确定性打印；
- Parser/Importer 的错误诊断；
- Verifier 的正例与反例；
- Pass Manager 与 IR 回归测试；
- canonicalization、常量折叠、CSE 中至少一种基础 Pass。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `mlir/`：IR 数据模型、文本格式、Verifier、Importer、Pass、Pass Manager；
- `tests/` 或 `tests/stage2/`：正例、反例、Pass 前后对比与 round-trip 测试；
- `stages/stage2/verify.sh`：本关验证命令入口；
- `stages/stage2/measure.py`：统计真实 IR 指标并写 `ir_metrics.json`；
- `evidence/stage2/`：只放本关证据，不覆盖其他关卡。

也可以使用 C++、Python 或两者混合实现，但必须：

- 提供稳定、可重复的模块边界；
- 不在导入器、Verifier 和 Pass 之间共享隐式全局状态；
- 不在本关修改 `include/ai_compiler_lab/` 的既有公开 ABI；
- 不改变 Stage 1 的 `gemm_tiled` / `gemm_naive` 行为。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage2/verify.sh
python3 stages/stage2/measure.py --quiet --output evidence/stage2/ir_metrics.json
```

因此：

- `verify.sh` 必须从仓库根目录可执行，以退出码 0 结束，并输出清晰的 PASS
  摘要；
- `measure.py` 必须接受 `--quiet` 和 `--output <path>`，并把合法 JSON 写到
  指定路径；
- 脚本不能依赖网络、未安装的 MLIR 或不可用的目标硬件；
- 脚本不能修改 `.quest/state.json` 或自动调用 `unlock`。

## 5. 必须完成的交付物

### 5.1 IR 模型与操作语义

必须实现至少以下操作或等价表示，并明确每个操作的操作数数量、属性、语义和
输出类型：

| 操作 | 推荐语义与 Verifier 规则 |
|---|---|
| `matmul` | 两个 rank-2 张量：`[M,K] x [K,N] -> [M,N]`；K 必须一致，dtype 必须一致 |
| `add` | 同 shape/dtype 逐元素相加；若支持广播，必须显式实现广播推导并拒绝不可广播形状；若不支持广播，形状必须完全一致 |
| `relu` | 一元逐元素 `max(x,0)`，输出 shape、dtype 与输入一致 |
| `softmax` | 必须指定操作轴；axis 在 `[0, rank)` 内；建议先只支持浮点 dtype；输出 shape 与输入一致 |
| `conv2d` | 输入和卷积核必须为 rank-4；明确并固定布局（例如 NHWC 或 NCHW）；检查通道数、stride、dilation、padding 和输出尺寸 |
| `constant` | 带 dtype、shape 与数值数据；数据长度和 shape 乘积必须一致 |
| `return` | 返回图输出引用；被引用的值必须存在且类型合法 |

建议在 `design.md` 中先写一张“类型/形状/布局规则表”，再开始编码。

### 5.2 Verifier

Verifier 必须能拒绝至少以下错误类别，并给出可定位错误的诊断信息：

1. `matmul` 的 K 不匹配；
2. 操作数 rank 错误，例如对 rank-3 张量执行普通 `matmul`；
3. dtype 不匹配或非法 dtype；
4. `add` 形状不匹配，或广播规则不合法；
5. `conv2d` 通道/stride/dilation/padding 非法；
6. `softmax` 的 axis 越界或缺失；
7. 非法属性、缺失必要属性、未知操作；
8. 操作数数量错误或引用未定义 SSA 值；
9. 文本格式错误或输出类型未声明/不匹配。

Verifier 必须是编译流程的硬门槛：导入后先验证，每个 Pass 结束后再次验证。

### 5.3 Importer / Parser 与确定性序列化

必须提供：

- 把文本 IR 导入为内存表示的入口；
- 对语法错误、未知操作、未定义值和非法属性的明确报错；
- 确定性打印/序列化；
- round-trip 测试：`parse -> print -> parse` 后结构等价，输出可重复；
- `evidence/stage2/dialect.mlir` 中至少包含一个真实可解析的
  `matmul + relu` 图，并建议再包含一个 `conv2d` 或 `softmax` 图。

### 5.4 基础优化 Pass

至少实现一个 canonicalization / 常量折叠 / CSE Pass。建议本关完成：

- 常量折叠：只折叠纯常量操作，不改变浮点舍入或溢出语义；
- CSE：相同操作、操作数、属性和类型的纯操作复用已有结果；
- 可选 DCE：只删除无副作用且无使用的节点，为 Stage 3 打基础。

必须提供 Pass 前后的 IR 或节点变化证据，并验证 Pass 后 IR 仍通过 Verifier。

### 5.5 Pass Pipeline 与 IR 回归测试

Pass Manager 必须：

- 按固定顺序执行已注册 Pass；
- 能在每个 Pass 后运行 Verifier；
- 失败时返回明确错误，不静默吞掉非法 IR；
- 提供可打印的 Pass 前后摘要，便于测试与复盘。

## 6. 推荐推进顺序（小任务清单）

以下只是学习顺序，不是独立状态机：

1. **任务 A**：在笔记中冻结 Tensor 类型、布局、dtype 和 op 语义表；
2. **任务 B**：实现内存中的 IR 数据模型和确定性打印；
3. **任务 C**：实现 Importer/Parser 与 round-trip；
4. **任务 D**：实现 Verifier 的正例和反例；
5. **任务 E**：实现至少一个基础 Pass 和 Pass Manager；
6. **任务 F**：编写 IR 回归测试与 Pass 前后对比；
7. **任务 G**：编写 `stages/stage2/measure.py`，从真实 IR 统计指标；
8. **任务 H**：填写 `design.md`、`retrospective.md`，运行 `check` 与
   `unlock`。

每一步完成后再推进下一步，避免把 Verifier 错误和 Pass 错误混在一起调试。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- 合法 `matmul` 与 `matmul + relu`；
- 多操作链（例如 `matmul -> add -> relu -> softmax`）；
- 至少一个合法 `conv2d`；
- `softmax` 在不同 rank/axis 下的合法输入；
- 常量节点、返回节点和常量折叠正例；
- `parse -> print -> parse` round-trip；
- Pass 运行前后 IR 均通过 Verifier；
- Pass 幂等性/稳定性：重复运行不产生无意义的持续变化。

### 7.2 反例测试

至少覆盖：

| 反例 | 期望 |
|---|---|
| `matmul` K 不一致 | 拒绝，诊断包含形状/维度信息 |
| rank 错误 | 拒绝 |
| `add` dtype 不一致 | 拒绝 |
| `conv2d` 通道数不一致 | 拒绝 |
| 非法 stride/dilation/padding | 拒绝 |
| `softmax` axis 越界或缺失 | 拒绝 |
| 未知 op 或缺失必要 operand | 拒绝 |
| 非法属性/未知属性键 | 拒绝 |
| 引用未定义 SSA 值 | 拒绝 |
| 语法错误的文本 IR | 导入失败且诊断清晰 |

反例测试的输出应写成“正确拒绝”的 PASS 记录，例如
`PASS: rejected matmul K mismatch`。不要在日志中打印 `FAILED`、`[FAIL]` 或
Python traceback，否则会被 `tools/gate.py` 的测试日志检查误判为失败。

## 8. 指标证据要求

本关没有运行时性能 benchmark，`evidence/stage2/ir_metrics.json` 记录真实
IR 统计。必须包含：

- `status: "passed"`；
- `stage: 2`；
- 非空 `metrics` 对象；
- 不含模板占位标记、空对象或复制粘贴的占位数字。

建议 `metrics` 至少记录：

- `op_histogram`：各操作真实计数；
- `num_ops_before_passes` / `num_ops_after_passes`；
- `constant_folded` / `cse_removed`（如果实现了对应 Pass）；
- `verifier_positive_cases` / `verifier_negative_cases`；
- `roundtrip_cases`；
- `pass_pipeline`：实际执行的 Pass 顺序。

`measure.py` 应从真实测试/IR 运行结果计算这些数字，而不是在脚本里写死。
如果指标来自静态 IR 统计，应在 `design.md` 中写明统计口径。

## 9. 证据文件与最小验收要求

| 证据 | 要求 |
|---|---|
| `evidence/stage2/tests.txt` | 由 `gate.py unlock` 自动生成；包含完整验证输出和清晰 PASS 摘要；至少 120 字符；无失败/超时/traceback |
| `evidence/stage2/ir_metrics.json` | 合法 JSON；`status: "passed"`、`stage: 2`、非空 `metrics`；真实指标 |
| `evidence/stage2/dialect.mlir` | 至少 200 字符；包含真实可解析的 `matmul + relu` 图；若为自定义 IR，明确标注不是 MLIR |
| `evidence/stage2/design.md` | 至少 600 字符；说明类型系统、op 语义、Verifier、Pass、MLIR/自定义 IR 选择 |
| `evidence/stage2/retrospective.md` | 至少 300 字符；记录实际结果、踩坑、限制与给 Stage 3 的契约 |

所有证据都必须移除模板占位标记。`tests.txt` 不要手工编辑。

## 10. 严格验收与通关命令

先运行只读检查：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 2
```

只有检查结果为 `READY` 时，才执行：

```bash
python3 tools/gate.py unlock --stage 2
python3 tools/gate.py status
```

`unlock` 会依次执行：

1. `bash stages/stage2/verify.sh`，并把真实输出写入 `tests.txt`；
2. `python3 stages/stage2/measure.py --quiet --output evidence/stage2/ir_metrics.json`；
3. 校验所有证据、JSON 字段和模板标记；
4. 全部通过后把 Stage 2 标记为 `COMPLETED`，Stage 3 变为 `ACTIVE`。

如果任何阻塞存在，Stage 2 保持 `ACTIVE`，不会解锁 Stage 3。

## 11. 常见失败模式

- 使用了自定义 IR，却在文档里声称“MLIR Dialect 已实现”；
- Verifier 只检查构造函数，没有对 Parser/Importer 得到的图重新验证；
- 反例测试没有断言具体错误，导致非法 IR 被静默接受；
- `add` 的广播规则不明确，或者只测试相同 shape；
- `conv2d` 没有验证通道、stride、dilation、padding 与输出尺寸；
- Pass 改变语义、删除活跃节点，或 Pass 后 IR 不再通过 Verifier；
- CSE 忽略属性/布局/dtype，错误合并了不同操作；
- `parse -> print -> parse` 不稳定，输出顺序依赖哈希遍历；
- `measure.py` 写死指标、复制占位 JSON，或未接受 `--output`；
- 测试日志把预期的反例拒绝写成 `FAILED`，触发门禁日志检查；
- 手工修改 `.quest/state.json` 或提前实现 Stage 3 融合。

## 12. 本关禁止事项

- 不要修改既有公开 C++/C ABI 或公开函数签名；
- 不要修改 `questline.json` 的阈值、证据路径或关卡配置；
- 不要手工编辑 `.quest/state.json`；
- 不要手写或伪造 `tests.txt`、`ir_metrics.json`；
- 不要把自定义 IR 冒充真实 MLIR；
- 不要在缺少 MLIR 时伪造 MLIR API/Pass 运行结果；
- 不要在本关实现 Stage 3 的融合或 Stage 4 的 lowering；
- 不要试图在 Stage 2 为 `LOCKED` 时调用 `unlock`。

## 13. 给 Stage 3 的接口契约

Stage 2 通关后，Stage 3 应能假设：

1. **合法输入**：所有进入优化 Pass 的 IR 都经过 Verifier；
2. **明确类型**：每个值都有 shape、dtype、rank、layout；
3. **明确纯操作与副作用**：至少能区分可安全优化/融合的纯算子和不可随意移动的节点；
4. **稳定表示**：IR 可确定性打印、解析和比较，便于回归测试与 diff；
5. **可扩展 Pass**：Pass Manager 可以注册新 Pass，并在 Pass 后重新验证；
6. **语义 oracle**：设计文档中明确给出的数学语义可用于后续 fused vs unfused 对比；
7. **限制透明**：不支持的操作、shape/广播规则和存储布局必须写明，不能留给 Stage 3 猜测。

## 14. 本关通关检查清单

- [ ] Stage 1 已 `COMPLETED`，Stage 2 当前为 `ACTIVE`；
- [ ] IR 类型、布局、dtype 和 op 语义已冻结并写入设计文档；
- [ ] 实现了规定的算子集合或等价表示；
- [ ] Verifier 能通过正例并拒绝列出的反例；
- [ ] Importer/Serializer 可 round-trip，有错误诊断；
- [ ] 至少一个基础 Pass 和 Pass Manager 已通过测试；
- [ ] `dialect.mlir` 含真实 `matmul + relu` 图，并诚实标注 IR 类型；
- [ ] `verify.sh`、`measure.py` 的可执行契约已实现；
- [ ] `ir_metrics.json` 为真实统计，不含占位内容；
- [ ] `design.md`、`retrospective.md` 已完成并移除模板占位标记；
- [ ] `python3 tools/gate.py check --stage 2` 为 READY；
- [ ] 只有在 READY 后才运行 `unlock --stage 2`。

建议节奏：先花 1–2 天冻结类型和 op 语义，再用 3–5 天实现 IR/Verifier/
Importer，用 2–4 天实现 Pass 与测试，最后留出复盘和证据整理时间。
