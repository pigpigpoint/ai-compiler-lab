# Stage 8 任务书：v1.0 系统集成、性能工程与求职交付

> 这是第八关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 7 为 `COMPLETED` 后，Stage 8 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 8（最终 Boss） |
| slug | `system-integration-career-delivery` |
| 主题 | v1.0 一键入口、CI、架构文档、最终性能报告与求职交付 |
| 前置 | Stage 7 `COMPLETED` |
| 建议投入 | 约 1 周（业余时间） |
| 测量方式 | 必须 `measurement_mode: "native"` |
| 硬阈值 | `best_speedup >= 1.0`，`geomean_speedup >= 1.0` |
| fallback | 禁止 |
| 硬证据 | `tests.txt`、`benchmark.json`、`architecture.md`、`resume.md`、`retrospective.md` |
| 解锁条件 | `check --stage 8` 为 READY，且 `unlock --stage 8` 全部通过 |

本关不是继续堆功能，而是把 Stage 1–7 的真实能力收口成可复现、可审计、
可公开展示的 v1.0。任何性能数字都必须能追溯到原始 JSON、日志或测试命令；
任何能力表述都必须与真实实现和本机条件一致。

## 1. 关卡目标与岗位能力意义

完成从“能写模块”到“能交付系统”的最后一公里：

- 提供一键 build / test / benchmark 入口，全流程失败可传播、结果可复现；
- 提供不依赖未安装硬件的 CI 或本地等效门禁；
- 完成端到端架构文档，说明数据流、buffer/workspace 生命周期与错误传播；
- 产出最终性能报告，所有数字可追溯到原始证据；
- 整理 3 个 STAR 项目故事、AI 编译器/加速库岗位简历条目与面试问答提纲；
- 在当前主机完成全量 native 验收，确认 v1.0 没有靠 fallback 或包装脚本过关。

对应 AI 编译器 / 加速库岗位的常见能力：构建与发布工程、自动化回归、
系统架构表达、性能归因与报告、多后端与运行时集成、跨层错误处理、
项目复盘、技术面试表达和简历证据化。

## 2. 前置依赖与严格顺序

开始前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 7
```

要求：

- Stage 7 必须为 `COMPLETED`，Stage 8 必须为 `ACTIVE`；
- 复用 Stage 1–7 的真实构建、测试、benchmark、IR、算子库、后端、
  框架与量化路径；
- 不修改 Stage 1–7 的公开 ABI、已有测试、已有证据和数值容差；
- 不修改 `questline.json` 或 `.quest/state.json`；
- 不通过替换 baseline、缩小问题规模或删除慢用例来“制造”加速比；
- 不在本关引入必须依赖 GPU、MLIR、Triton、PyTorch/ONNX 或联网下载的
  核心验收路径。

## 3. 本关知识点清单

### 3.1 发布与可复现工程

- 一键构建、测试与 benchmark 的职责拆分；
- 退出码传播、标准输出摘要与错误信息；
- 构建目录隔离、可复用缓存与重复构建；
- 环境、工具链、编译选项与输入形状的记录；
- 无网络、无专有硬件时的可复现验收。

### 3.2 CI 与回归门禁

- 本地 `ci` 脚本与远端 CI 配置的一致性；
- 编译、单元测试、集成测试、反例测试和证据结构校验；
- 缺失可选硬件/依赖时的明确跳过策略，禁止假通过；
- 日志留存、失败定位与最小依赖原则。

### 3.3 系统架构与运行语义

- 前端/图导入、IR、Pass、Lowering、Runtime、算子库和量化的分层职责；
- 张量与 buffer 的所有权、别名、生命周期、对齐与尺寸计算；
- workspace 的分配、复用、释放和峰值内存；
- C ABI 错误码到 Python 绑定、运行时和用户接口的传播；
- 后端能力检测、dispatch 与显式 fallback 的边界。

### 3.4 性能工程与证据链

- baseline 与 candidate 的公平定义；
- 预热、重复测量、聚合方式与方差；
- 硬件、编译器、形状、线程数和数据类型的完整记录；
- native 实测与静态指标的严格区分；
- 数字到 JSON 字段、日志或测试命令的可追溯关系；
- 失败实验、无收益实验和限制的诚实记录。

### 3.5 求职表达

- STAR：Situation、Task、Action、Result；
- 每个故事同时说明取舍、限制与可复用经验；
- 简历条目使用“动作 + 技术 + 可验证结果 + 范围”；
- 面试问答按 IR、优化、Lowering、内存、后端、量化、工程与项目深挖组织；
- 不把通用能力映射说成此芯科技官方 JD，不编造岗位要求或硬件数据。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `scripts/`：一键 `build.sh`、`test.sh`、`benchmark.sh`、`ci.sh`；
- `.github/workflows/ci.yml` 或作者选定的 CI 配置：远端执行与本地等价的
  最小回归；
- `stages/stage8/verify.sh`：本关全量验证入口；
- `stages/stage8/benchmark.py`：最终 native 基准与 `benchmark.json` 生成入口；
- `evidence/stage8/`：最终证据，只放本关证据，不覆盖其他关卡；
- 架构与求职最终文档可同时维护在 `docs/`，但 `evidence/stage8/` 中的副本
  必须是自包含、可独立审阅的最终版本。

约束：

- 不改变既有公开头文件、C ABI、Python 绑定签名和算子语义；
- 不复制或改写 Stage 1–7 的证据来制造“全量通过”；
- 一键脚本必须真实调用构建/测试/benchmark，不能用 `echo PASS`、`|| true`
  或固定输出代替执行；
- 最终验收不得使用 fallback，不得以静态分析冒充 native 运行结果；
- 不自动执行 Git 初始化、提交或推送，也不代为创建或修改 `LICENSE`。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage8/verify.sh
python3 stages/stage8/benchmark.py --quick --quiet --output evidence/stage8/benchmark.json
```

因此必须满足：

- `verify.sh` 可从仓库根目录执行，以退出码 0 结束，并输出清晰 PASS 摘要；
- `verify.sh` 覆盖一键构建、全量测试、CI 等价检查、证据结构和反例测试；
- `benchmark.py` 支持 `--quick`、`--quiet`、`--output <path>`；
- `benchmark.py` 只生成 `measurement_mode: "native"` 的真实结果；无法执行
  本机路径时应明确失败，不能降级为 fallback；
- 一键脚本必须可离线运行，不依赖未安装硬件与外部服务；
- 所有脚本不得修改 `.quest/state.json`，不得自动调用 `unlock`。

建议同时提供以下稳定入口，并在 README 中写明：

```bash
bash scripts/build.sh
bash scripts/test.sh
bash scripts/benchmark.sh --quick --output evidence/stage8/benchmark.json
bash scripts/ci.sh
```

脚本名称可以按实际工程统一，但入口职责、退出码语义和离线可复现要求不可
省略。

## 5. 必须完成的交付物

### 5.1 一键 build / test / benchmark

必须提供从仓库根目录出发的一键入口：

- **build**：配置并构建全部已交付目标，失败时非零退出；
- **test**：运行 C++、Python、阶段回归和反例测试，任一失败时非零退出；
- **benchmark**：运行最终 native 对比，验证正确性后生成 JSON；
- **clean rebuild**：使用独立构建目录确认没有依赖未提交的旧产物；不得删除
  用户已有目录或证据；
- 一键入口与手动命令行为一致，并记录实际执行的命令。

### 5.2 CI 或本地等效门禁

必须提供可自动执行的 CI 配置或本地等效门禁，并满足：

- 在标准 x86_64 Linux 环境可执行；
- 不依赖 GPU、CUDA、Triton、MLIR、PyTorch/ONNX 或联网下载；
- 至少执行：配置构建、全量测试、证据结构校验、公共 ABI 冒烟检查；
- 对缺失的可选能力明确输出 `SKIP` 与原因，不能输出虚假的 `PASS`；
- 远端 CI 只作为回归门禁，不能替代作者本机的 Stage 8 native 验收；
- 无密钥、无硬编码个人绝对路径、无破坏性命令。

若暂时不启用远端 CI，必须提供 `scripts/ci.sh` 作为可在本地完整复跑的
等效门禁，并在复盘中说明未启用远端服务的原因。

### 5.3 架构文档

`evidence/stage8/architecture.md` 必须说明：

1. **组件与职责**：图输入、IR/Verifier、优化 Pass、Lowering、Runtime、
   算子库、量化与测试/证据模块各自负责什么；
2. **端到端数据流**：从固定模型或算子输入，经过 IR 与优化、Lowering、
   调度/后端选择、buffer 分配，到结果校验和性能输出；
3. **控制流与 dispatch**：能力检测、目标选择、fallback 边界和错误返回；
4. **Buffer 与 workspace 生命周期**：输入/输出/临时 buffer 的归属、尺寸、
   对齐、复用、别名约束、释放时机与峰值占用；
5. **错误传播**：C ABI 错误码、Python 绑定、运行时和脚本层的传播规则，
   以及“不静默失败”的保证；
6. **证据流水线**：测试、benchmark、JSON、日志和文档之间如何保持可追溯；
7. **已知限制**：本机无 GPU/MLIR/Triton/PyTorch 等条件对交付能力的真实
   影响，以及哪些结论仅来自静态验证。

架构文档必须与真实代码结构一致，不能只写理想架构图。

### 5.4 最终性能报告

最终性能结论必须满足：

- 最终性能报告写入 `evidence/stage8/architecture.md` 的独立章节，原始数据
  保留在 `evidence/stage8/benchmark.json`，不得另造一套无法追溯的数字；
- 明确 baseline 与 candidate 来源，二者在相同环境、形状、dtype、线程设置
  和正确性门槛下比较；
- 至少覆盖代表性 GEMM 与融合算子，并说明是否包含端到端模型路径；
- 记录机器、编译器、编译选项、预热次数、重复次数和聚合口径；
- 正确性先于计时；任一结果超差时不得进入性能结论；
- 所有出现在架构、简历或复盘中的数字，都能定位到
  `evidence/stage8/benchmark.json`、阶段证据 JSON 或测试日志中的具体字段；
- 静态指标、模拟器结果和 native 实测必须分栏说明，禁止混写；
- 记录失败实验、性能回退和未解决瓶颈，不只展示最好数字。

### 5.5 三个 STAR 项目故事

`evidence/stage8/resume.md` 必须包含 **3 个** 基于真实关卡工作的 STAR 故事，
建议分别覆盖：

1. C++/C ABI/绑定与缓存分块 GEMM（Stage 1、4、5）；
2. 自定义 IR、图优化与算子融合（Stage 2、3）；
3. 算子库/第二后端/框架集成与量化（Stage 5、6、7）。

每个故事必须包含：

- **Situation**：真实背景与约束；
- **Task**：要解决的工程问题与成功标准；
- **Action**：关键设计、备选方案、取舍和实现细节；
- **Result**：由证据支持的结果，写清测试、性能或覆盖率；
- **Trade-off / Limitation**：代价、未覆盖范围、无硬件或 fallback 边界；
- **Evidence**：对应源码、测试或证据文件路径。

故事必须能在 60–90 秒内口头讲清，也能在追问时下钻到实现。没有真实加速
数据的部分不得写成 native 加速比。

### 5.6 简历条目与面试问答提纲

必须提供：

- 3–5 条面向 AI 编译器 / 加速库岗位的简历条目；
- 每条包含技术动作、工程范围、可验证结果和证据出处；
- 按主题整理的面试问答提纲，至少覆盖：项目架构、IR/Verifier、图优化与
  融合合法性、tiling/向量化、buffer/workspace、数值稳定、Roofline、目标
  后端、PTQ、性能测量与工程取舍；
- 针对每条简历描述准备“为什么这样做、还有什么方案、如何验证、失败过什么”
  的追问要点；
- 明确说明能力映射是通用岗位准备，不声称获得此芯科技官方 JD 或内部信息。

### 5.7 全量 native 最终验收

必须运行：

- 全部 C++ 与 Python 测试；
- Stage 1–7 的回归入口；
- 公共 ABI / 绑定冒烟检查；
- 最终 native benchmark；
- 证据结构和数字追溯检查。

本关禁止 fallback：`benchmark.json` 必须为 native，且满足
`best_speedup >= 1.0`、`geomean_speedup >= 1.0`。若当前 x86_64 主机无法
执行真实路径，应修复构建或测试，而不是伪造数据或改用 fallback。

## 6. 推荐推进顺序（小任务清单）

1. **任务 A**：盘点 Stage 1–7 的真实入口、证据与未解决限制，冻结 v1.0 范围；
2. **任务 B**：实现一键 build/test/benchmark 脚本与严格退出码；
3. **任务 C**：实现 `scripts/ci.sh` 和可选远端 CI 配置，验证无硬件依赖；
4. **任务 D**：整理端到端架构、数据流、buffer/workspace 与错误传播文档；
5. **任务 E**：实现最终 `stages/stage8/benchmark.py` 并生成 native JSON；
6. **任务 F**：核对所有性能数字与证据字段，补齐 traceability 表；
7. **任务 G**：编写 3 个 STAR 故事、简历条目和面试问答提纲；
8. **任务 H**：完成反例、重复运行与本地 CI 等价验收，写 `retrospective.md`；
9. **任务 I**：运行 `check --stage 8`，确认 READY 后执行 `unlock --stage 8`。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- 一键 build 在独立构建目录成功，返回 0；
- 一键 test 运行全部既有与新增测试并返回 0；
- CI/本地等效门禁在无 GPU、无 Triton、无 MLIR、无 PyTorch 的环境可完成；
- 最终 benchmark 为 native，正确性全部通过且达到 1.0 阈值；
- `architecture.md`、`resume.md`、`retrospective.md` 满足最小长度与内容要求；
- 文档中的每个性能数字都能找到对应证据字段或日志；
- 连续重复运行同一 benchmark 的结果处于可解释的波动范围；
- `verify.sh` 与 `benchmark.py` 可直接从仓库根目录执行。

### 7.2 反例测试

必须验证以下情况被拒绝、失败或安全处理：

| 反例 | 期望行为 |
|---|---|
| 构建失败 | 一键入口返回非零退出码，不继续输出 `PASS` |
| 任一测试失败 | `verify.sh` 失败，不生成“全量通过”结论 |
| 可选硬件/依赖缺失 | 明确 `SKIP` 与原因，不得伪装成已执行 |
| Stage 8 benchmark 尝试使用 fallback | 门禁阻断，必须保持 native |
| baseline 被替换或形状不一致 | 基准失败或报告无效 |
| 文档数字找不到证据出处 | 追溯检查失败，删除或更正该数字 |
| 模板占位标记残留 | 证据校验失败 |
| C ABI/绑定签名被破坏 | 冒烟测试失败 |
| 一键脚本用固定输出冒充测试 | 脚本审查与测试失败 |
| 把静态代码生成写成 native 加速比 | 文档/证据校验失败 |
| 宣称获得此芯科技官方 JD 或硬件数据 | 明确判定为不实表述，必须删除 |
| 验收脚本执行 Git 操作或创建 `LICENSE` | 判定越界，必须移除该行为 |

预期被拒绝的测试应打印 `PASS: rejected ...`，不要打印 `FAILED` 或 traceback。

## 8. 指标与证据要求

### 8.1 最终 `benchmark.json`

`evidence/stage8/benchmark.json` 至少必须包含：

```json
{
  "stage": 8,
  "status": "passed",
  "measurement_mode": "native",
  "fallback": false,
  "correctness": {
    "all_passed": true
  },
  "comparison": {
    "best_speedup": 1.0,
    "geomean_speedup": 1.0,
    "threshold_passed": true
  }
}
```

上面的数值只是字段结构示意，实际值必须由真实运行生成。硬门槛：

- `stage` 必须为 `8`；
- `status` 必须为 `"passed"`；
- `measurement_mode` 必须为 `"native"`；
- 不允许 `fallback: true`；
- `correctness.all_passed` 必须为 `true`；
- `comparison.threshold_passed` 必须为 `true`；
- `comparison.best_speedup >= 1.0`；
- `comparison.geomean_speedup >= 1.0`。

为便于审计，建议额外记录 `environment`、`cases`、`timing`、`commands` 和
`evidence` 字段，包含真实形状、样本数、预热/重复次数、聚合方式和证据路径。

### 8.2 数字追溯规则

建立一份可人工核查的追溯关系：

- 架构实现描述 → 源码路径与测试名称；
- 性能结论 → `evidence/stage8/benchmark.json` 的字段路径；
- 历史阶段指标 → 对应 `evidence/stageN/` 文件；
- STAR 故事和简历条目 → 具体证据文件及字段；
- 未实测能力 → 明确标注“未实测”或“仅静态验证”，不给出伪加速比。

无法追溯的数字不得进入最终文档、简历或口头总结。

### 8.3 证据文件与最小要求

| 证据 | 要求 |
|---|---|
| `evidence/stage8/tests.txt` | `unlock` 自动生成；至少 160 字符；覆盖一键构建、全量测试与 CI 等价检查；无失败或 traceback |
| `evidence/stage8/benchmark.json` | native、禁止 fallback；满足 stage 8 与 1.0 阈值；字段和证据一致 |
| `evidence/stage8/architecture.md` | 至少 800 字符；包含组件、数据流、buffer/workspace、错误传播、证据链与限制 |
| `evidence/stage8/resume.md` | 至少 500 字符；包含 3 个 STAR 故事、简历条目、面试问答提纲和指标出处 |
| `evidence/stage8/retrospective.md` | 至少 400 字符；包含全项目复盘、能力短板与后续 90 天计划 |

所有证据必须移除模板占位标记。`tests.txt` 不得手写。

## 9. 严格验收与通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 8
```

检查为 `READY` 后：

```bash
python3 tools/gate.py unlock --stage 8
python3 tools/gate.py status
```

`unlock` 会运行 `stages/stage8/verify.sh` 与最终测量命令，自动生成
`tests.txt` 与 `benchmark.json`，并校验全部证据。只有全部通过，
Stage 8 才会变为 `COMPLETED`，项目进度达到 `8/8`。

## 10. 常见失败模式

- 一键脚本只是把旧命令拼起来，却没有错误传播；
- CI 依赖 GPU/MLIR/Triton/PyTorch，导致标准环境失败；
- CI 在缺少能力时直接输出 `PASS`，掩盖未执行；
- `verify.sh` 只检查文件存在，不运行真实测试；
- Stage 8 为了过阈值切回 fallback 或修改 baseline；
- 架构文档与代码不一致，漏写 buffer/workspace 或错误传播；
- 性能报告只有漂亮的最终数字，没有环境、样本和原始字段；
- 简历或口头故事把静态指标说成实测加速比；
- STAR 故事只有 Result，没有关键取舍和失败经验；
- 性能数字在 JSON、README、简历之间互相矛盾；
- 验收脚本越界执行 Git 初始化、提交、推送或创建 `LICENSE`；
- 把通用岗位能力映射写成此芯科技官方 JD 或招聘承诺。

## 11. 本关禁止事项

- 不要修改公开 ABI、既有函数签名、Stage 1–7 测试或已有证据；
- 不要修改 `questline.json` 的阈值/路径或手工编辑 `.quest/state.json`；
- 不要手写 `tests.txt`、伪造 `benchmark.json` 或删除慢用例；
- 不要在 Stage 8 使用 fallback，或把静态指标包装为 native 实测；
- 不要编造硬件、工具链、岗位信息、性能数字或用户经历；
- 不要以 `echo PASS`、`|| true` 或只检查文件存在代替真实执行；
- 不要在验收脚本中执行 Git 初始化、提交、推送；
- 不要创建或修改 `LICENSE`，开源许可由作者自行决定；
- 不要为了让 CI 通过而要求未安装的 GPU、MLIR、Triton 或框架依赖；
- 不要宣称取得了此芯科技官方 JD、内部信息或未经验证的岗位结论。

## 12. 开源交接边界

当 Stage 8 为 `COMPLETED` 时，仓库即可作为 v1.0 候选版本交给作者。此时
应确保：

1. `README.md` 的位置、状态、限制和学习入口与实际一致；
2. `evidence/`、`docs/` 与脚本中的路径不包含敏感主机信息；
3. 最终性能报告、架构文档、STAR 故事与原始证据相互一致；
4. 作者可以自行决定是否添加 `LICENSE`、初始化 Git、提交并推送到 GitHub；
5. 本关代码与脚本不代替作者执行任何 Git 或开源许可操作。

## 13. 本关通关检查清单

- [ ] Stage 7 已 `COMPLETED`，Stage 8 当前为 `ACTIVE`；
- [ ] 一键 build/test/benchmark 入口可从仓库根目录独立执行；
- [ ] CI 或本地等效门禁可在无专用硬件环境完成，且无假通过；
- [ ] `architecture.md` 覆盖组件、数据流、buffer/workspace、错误传播与限制；
- [ ] 最终 benchmark 为 native，禁止 fallback，满足 `best_speedup >= 1.0`、
      `geomean_speedup >= 1.0`；
- [ ] 所有性能数字可追溯到 JSON 字段、日志或测试命令；
- [ ] `resume.md` 含 3 个 STAR 故事、3–5 条简历条目与面试问答提纲；
- [ ] `retrospective.md` 含全项目复盘、能力短板与后续 90 天计划；
- [ ] 证据无模板占位标记，满足最小长度与 JSON 字段要求；
- [ ] 未修改既有 ABI、测试、`questline.json` 与 `.quest/state.json`；
- [ ] 未执行 Git 操作，未创建或修改 `LICENSE`；
- [ ] `check --stage 8` 为 READY 后才执行 `unlock --stage 8`。
