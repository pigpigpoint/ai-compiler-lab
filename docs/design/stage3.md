# Stage 3 任务书：图优化、算子融合与收益分析

> 这是第三关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 2 为 `COMPLETED` 后，Stage 3 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 3 |
| slug | `graph-optimization-fusion` |
| 主题 | 常量折叠、DCE、CSE、布局传播、算子融合与真实收益 |
| 前置 | Stage 2 `COMPLETED` |
| 建议投入 | 1–2 周（业余时间） |
| 测量方式 | 主机真实执行，`measurement_mode: "native"` |
| 硬阈值 | `best_speedup >= 1.05`，`geomean_speedup >= 1.0` |
| fallback | **禁止** |
| 硬证据 | `tests.txt`、`benchmark.json`、`design.md`、`retrospective.md` |
| 解锁条件 | `check --stage 3` 为 READY，且 `unlock --stage 3` 全部通过 |

## 1. 关卡目标与岗位能力意义

把 Stage 2 的可验证 IR 变成可执行、可优化的图编译器：

- 实现基础数据流优化：常量折叠、死代码消除、公共子表达式消除；
- 实现布局传播，但只在布局语义明确且合法时传播；
- 实现 `matmul + bias + relu` 融合，以及至少一条连续 elementwise 链融合；
- 用融合合法性规则拒绝不安全或收益不成立的融合；
- 在真实可执行后端上比较 fused 与 unfused，给出可复现的性能数据。

对应岗位能力：数据流分析、图优化、算子融合 legality、布局/形状推导、
寄存器与访存压力评估、优化前后正确性与性能对比。

本关的每个优化都必须以“语义等价”为前提；性能收益是优化后的结果，不是
证明正确性的替代品。

## 2. 前置依赖与严格顺序

开始前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 2
```

要求：

- Stage 2 必须为 `COMPLETED`，Stage 3 必须为 `ACTIVE`；
- 复用 Stage 2 的 IR、Verifier、确定性打印和 Pass Manager；
- 不修改 Stage 1/Stage 2 的公开 ABI、既有测试和已有证据；
- 不修改 `questline.json` 或 `.quest/state.json`；
- 本关必须有真实可执行路径；不能只输出优化后的 IR 文本就声称获得加速。

推荐直接复用 Stage 2 的参考语义求值器，或在 `runtime/` 中添加仅供本关测试
使用的可执行解释/运行时桥接。若要调用优化后的 C++ kernel，请把内部接口放在
独立模块中，不改变现有公开函数签名。

## 3. 本关知识点清单

- 纯操作、副作用、使用-定义链；
- 常量折叠及其浮点语义边界；
- 死代码消除（DCE）的活跃性判断；
- 公共子表达式消除（CSE）的比较键；
- 布局属性、布局传播与布局转换的代价；
- 算子融合的 pattern、legality 与收益判断；
- 融合减少的中间张量读写、增加的计算/寄存器压力；
- 基准测试中的 warm-up、重复测量、中位数/最小值与噪声控制。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `mlir/` 或既有 IR 模块：优化 Pass、融合 pattern、legality 判断；
- `runtime/`：语义参考求值、fused/unfused 可执行路径；
- `kernels/` 或独立内部模块：若需要真实 CPU kernel，可在不破坏公开 ABI 的
  前提下实现；
- `tests/` 或 `tests/stage3/`：Pass 单测、legality 反例、数值一致性测试；
- `stages/stage3/verify.sh`：验证入口；
- `stages/stage3/benchmark.py`：真实 native 基准入口。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage3/verify.sh
python3 stages/stage3/benchmark.py --quick --quiet --output evidence/stage3/benchmark.json
```

因此：

- `verify.sh` 必须可从仓库根目录执行，以退出码 0 结束，并输出清晰 PASS 摘要；
- `benchmark.py` 必须支持 `--quick`、`--quiet`、`--output <path>`；
- 基准脚本必须真正执行 fused 与 unfused 路径，不能只计算静态指令数；
- 不依赖 GPU、Triton、MLIR 或网络；必须能在当前 CPU 环境运行；
- 脚本不能修改 `.quest/state.json`，不能自动调用 `unlock`。

## 5. 必须完成的交付物

### 5.1 优化 Pass 与固定顺序

至少实现以下 Pass，并明确实际运行顺序：

1. **常量折叠**：折叠纯常量表达式；不改变 dtype、shape 或浮点语义；
2. **DCE**：删除无副作用、无使用且不影响图输出的节点；
3. **CSE**：仅合并操作类型、操作数、属性、dtype、shape/layout 完全一致的
   纯操作；
4. **布局传播**：仅在布局兼容或有明确合法转换时传播，不能偷偷改变数据顺序；
5. **融合**：把符合 legality 的相邻算子组合成 fused op。

每执行一个 Pass 后都必须重新运行 Verifier，确保中间 IR 始终合法。

### 5.2 必须覆盖的融合模式

至少完成以下两类融合：

1. **主融合**：`matmul + bias add + relu`
   - 允许 bias 以合法广播方式进入；
   - 必须验证输入/权重/bias/shape/dtype/layout；
   - 输出必须与 unfused 结果在约定容差内一致。
2. **连续 elementwise 链融合**：至少一条由两个或以上 elementwise 操作组成的
   链（例如 `add + relu`、`mul + add + relu`）。
   - 链中所有节点必须是可融合的纯操作；
   - 需要显式处理广播、dtype 和布局；
   - 不能把存在非法广播、越界风险或副作用依赖的链强行融合。

### 5.3 融合 legality 条件

必须在 `design.md` 中列出并在测试中覆盖：

- 输入/输出 shape、rank、dtype 兼容；
- 广播规则合法，且不产生超出目标形状的访问；
- 布局兼容，或存在明确、语义正确的布局转换；
- 被融合节点是纯操作，没有不可移动的副作用；
- 不存在破坏语义的 in-place alias；
- 中间结果只被融合链内部使用，或外部使用已被正确保留；
- 属性（如 softmax axis、relu 类型、padding/stride）在融合后仍可表达；
- 对临时 buffer/寄存器压力有明确上限，超出时拒绝融合；
- 融合后仍能通过 Verifier，且失败时有明确拒绝原因。

### 5.4 数值等价与误差评估

- 使用确定性随机种子和固定输入；
- 至少覆盖多个形状：方阵、非方阵、非整除尺寸和尾块；
- 比较 reference、unfused、fused 的输出；
- 在测量前声明容差，例如 FP32 的 `rtol`/`atol`，并记录最大绝对误差、
  最大相对误差/均方误差；
- 检查是否存在 NaN/Inf、越界和未初始化输出；
- 若融合改变累加顺序，必须在 `design.md` 中说明误差变化和适用边界。

## 6. 推荐推进顺序（小任务清单）

1. **任务 A**：冻结 Pass 顺序、融合 pattern 和 legality 规则；
2. **任务 B**：实现常量折叠、DCE、CSE；
3. **任务 C**：实现布局属性的推导与合法传播；
4. **任务 D**：实现 `matmul + bias + relu` 融合；
5. **任务 E**：实现连续 elementwise 链融合和拒绝路径；
6. **任务 F**：接入真实可执行后端，实现 fused 与 unfused 运行；
7. **任务 G**：实现 `benchmark.py`，记录环境、形状、样本和原始结果；
8. **任务 H**：填写 `design.md`、`retrospective.md`，运行 `check` / `unlock`。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- 常量折叠：可折叠子图被替换为常量，结果数值一致；
- DCE：删除死节点，保留活跃节点和输出；
- CSE：重复纯表达式合并，结果一致；
- 布局传播：合法布局不改变逻辑结果；
- `matmul + bias + relu` 融合成功，fused 与 unfused 数值一致；
- elementwise 链融合成功；
- 非整除尺寸、尾块和边界 shape 正确；
- Pass 后 IR 仍通过 Stage 2 Verifier；
- 多次运行 fused/unfused 结果可重复。

### 7.2 反例测试

必须验证不合法融合会被拒绝，至少包括：

| 反例 | 期望行为 |
|---|---|
| bias shape 与 matmul 输出不可广播 | 拒绝融合，保留原图或报错 |
| 节点 dtype 不一致 | 拒绝融合 |
| 存在不兼容布局 | 拒绝或插入合法布局转换 |
| 副作用/不可移动操作 | 拒绝融合 |
| in-place 别名会破坏输入/中间值 | 拒绝融合 |
| 广播会产生越界访问 | 拒绝融合 |
| 属性无法用融合 op 表达 | 拒绝融合 |
| 寄存器/临时 buffer 超预算 | 拒绝融合并记录原因 |
| 融合模式中缺少必要 operand | Verifier 拒绝 |
| unfused/fused 结果超出容差 | 测试失败，不能放行 |

预期被拒绝的测试应打印 `PASS: rejected unsafe fusion ...`，不要打印
`FAILED` 或 traceback。

## 8. 性能证据要求

### 8.1 基准设计

`benchmark.py` 必须执行真实的 fused 与 unfused 路径：

- 使用相同输入、相同形状、相同线程数和相同编译优化级别；
- 固定并记录随机种子；
- 包含 warm-up，避免第一次运行/cold cache 干扰；
- 每个配置重复测量足够次数，记录原始样本和中位数/最小值；
- 明确 baseline 是 unfused 的同一执行路径，不能故意放慢 baseline；
- 验证 fused 输出确实被使用，避免编译器优化掉计算；
- 不得只测单一、极度偏向融合的“玩具形状”；至少覆盖多个形状，
  并包含非整除尺寸。

### 8.2 `benchmark.json` 硬字段

必须满足 `tools/gate.py` 的校验：

```json
{
  "stage": 3,
  "status": "passed",
  "measurement_mode": "native",
  "correctness": {
    "all_passed": true
  },
  "comparison": {
    "best_speedup": 0.0,
    "geomean_speedup": 0.0,
    "threshold_passed": true
  }
}
```

上面的数值只是字段示意，实际值必须由真实运行生成。硬门槛：

- `best_speedup >= 1.05`；
- `geomean_speedup >= 1.0`；
- `measurement_mode` 必须是 `native`；
- 本关**不允许 fallback**。

建议额外记录：

- CPU/编译器/编译选项/线程数等环境信息；
- 各 shape 的 unfused/fused 时间、加速比和误差；
- Pass 前后节点数、成功融合的节点数、拒绝融合的用例数；
- 估算的中间张量读写减少量（需明确标注为静态估算，不可替代实测加速比）。

## 9. 证据文件与最小验收要求

| 证据 | 要求 |
|---|---|
| `evidence/stage3/tests.txt` | `unlock` 自动生成；至少 120 字符；覆盖优化合法性、数值一致性、拒绝路径；无失败/traceback |
| `evidence/stage3/benchmark.json` | native；`status: "passed"`、`stage: 3`、`correctness.all_passed: true`、`comparison.threshold_passed: true`；`best_speedup >= 1.05`、`geomean_speedup >= 1.0` |
| `evidence/stage3/design.md` | 至少 600 字符；说明 Pass 顺序、融合条件、布局推导、内存/寄存器影响、测量方法 |
| `evidence/stage3/retrospective.md` | 至少 300 字符；记录实际数据、失败实验、收益/回退案例、给 Stage 4 的契约 |

所有证据都必须移除模板占位标记。`tests.txt` 不得手写。

## 10. 严格验收与通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 3
```

检查为 `READY` 后：

```bash
python3 tools/gate.py unlock --stage 3
python3 tools/gate.py status
```

`unlock` 会运行 `verify.sh` 和 native `benchmark.py`，生成真实 `tests.txt`
和 `benchmark.json`，并校验所有证据。只有全部通过，Stage 4 才会变为 `ACTIVE`。

## 11. 常见失败模式

- 只融合 `matmul + relu`，遗漏必须的 bias 或连续 elementwise 链；
- 融合版本其实只是调用 unfused 函数，却报告“融合加速”；
- 基准中 baseline 与 fused 使用不同形状、线程数、编译选项或输入；
- 只测整除尺寸，未覆盖尾块和广播边界；
- 把不可广播的形状强行融合，或在融合后越界读取；
- 忽略 bias 广播，导致 `[M,N] + [N]` 等场景出错；
- DCE 删除有副作用节点或仍被图输出使用的节点；
- CSE 忽略属性/dtype/layout，误合并不同语义的操作；
- 布局传播直接改变数据顺序，却没有合法转换；
- 浮点容差未声明，或通过放宽容差掩盖错误；
- 用未实测的“减少访存估算”替代 native benchmark；
- 伪造 `benchmark.json`，或使用 fallback 绕过阈值；
- 反例测试日志打印 `FAILED`，导致门禁判定测试日志失败。

## 12. 本关禁止事项

- 不要修改公开 ABI、既有函数签名或 Stage 1/2 的接口；
- 不要修改 `questline.json` 的阈值、证据路径或关卡配置；
- 不要手工编辑 `.quest/state.json` 或伪造 `tests.txt`；
- 不要使用 fallback 或静态估算替代本关要求的 native benchmark；
- 不要伪造 CPU/GPU/RVV/SVE2/PTX 性能；
- 不要提前实现 Stage 4 的 lowering/tiling/vectorization；
- 不要跳过 Verifier 直接运行优化 Pass。

## 13. 给 Stage 4 的接口契约

Stage 3 必须把以下内容冻结并交给 Stage 4：

1. **已验证的融合 IR**：每个 fused op 的输入、输出、shape、dtype、layout 和
   属性含义；
2. **融合 legality**：哪些模式、边界和压力条件可融合，拒绝原因如何表示；
3. **Pass 顺序与不变量**：优化后 IR 必须通过 Verifier，语义保持已由 golden
   数据验证；
4. **golden/oracle**：至少一组固定输入和 fused/unfused/reference 结果，供
   lowering 后继续对比；
5. **布局和内存约束**：目标 lowering 不能假设未知的布局或越界安全的中间
   表示；
6. **基准形状与容差**：Stage 4 和 Stage 5 复用同一数学语义与比较方法，避免
   通过更换 baseline 获得虚假加速。

## 14. 本关通关检查清单

- [ ] Stage 2 已 `COMPLETED`，Stage 3 当前为 `ACTIVE`；
- [ ] 常量折叠、DCE、CSE、布局传播、融合均有明确顺序与测试；
- [ ] `matmul + bias + relu` 融合与连续 elementwise 链融合均已实现；
- [ ] 融合 legality 条件和拒绝路径已覆盖正反例；
- [ ] fused/unfused/reference 在多个形状和尾块上数值一致；
- [ ] 真实 native benchmark 满足 `best_speedup >= 1.05` 和
      `geomean_speedup >= 1.0`；
- [ ] `benchmark.json` 字段满足门禁，且不使用 fallback；
- [ ] `design.md` 与 `retrospective.md` 已完成并移除模板占位标记；
- [ ] `verify.sh` 与 `benchmark.py` 可在当前主机独立执行；
- [ ] `check --stage 3` 为 READY 后才执行 `unlock --stage 3`。
