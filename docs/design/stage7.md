# Stage 7 任务书：AI 框架集成、算子覆盖率与 INT8 量化

> 这是第七关的完整任务设计与验收边界，不是实现答案。
> 只有 Stage 6 为 `COMPLETED` 后，Stage 7 才会变为 `ACTIVE`。

## 0. 通关卡片

| 项目 | 要求 |
|---|---|
| 关卡 | Stage 7 |
| slug | `framework-integration-quantization` |
| 主题 | PyTorch/ONNX 图导入、算子覆盖与 fallback、INT8 PTQ |
| 前置 | Stage 6 `COMPLETED` |
| 建议投入 | 1–2 周（业余时间） |
| 测量方式 | 有依赖/硬件时 native；缺失时允许显式 fallback |
| 硬阈值 | 精度证据通过；native 时 `best_speedup >= 1.0`，`geomean_speedup >= 1.0` |
| fallback | 允许，但不得伪造框架集成或加速比 |
| 硬证据 | `tests.txt`、`accuracy.json`、`benchmark.json`、`design.md`、`retrospective.md` |
| 解锁条件 | `check --stage 7` 为 READY，且 `unlock --stage 7` 全部通过 |

本关最容易出现“假集成”：没有安装 PyTorch/ONNX，却写一个自定义 JSON 图
然后声称“完成 PyTorch 集成”。这是明确禁止的。依赖缺失时必须标注替代
路径，并如实记录限制。

## 1. 关卡目标与岗位能力意义

把编译器接到真实模型输入与量化推理场景：

- 实现至少一个真实框架输入路径（PyTorch 或 ONNX）；
- 统计并解释算子覆盖率、fallback 比例与不支持算子原因；
- 实现 INT8 PTQ 校准与推理路径，至少覆盖 GEMM 与一个融合算子；
- 在固定小模型/固定输入上比较 FP32 与 INT8 的精度和延迟；
- 提供模型级正确性回归与可复现的 `accuracy.json`、`benchmark.json`。

对应 AI 编译器岗位的常见能力：PyTorch/ONNX 图导出与导入、算子覆盖与图切分、
校准、INT8 量化与反量化、Accuracy/Latency 联合评估、模型级回归测试。

## 2. 前置依赖与严格顺序

开始前：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py status
python3 tools/gate.py check --stage 6
```

要求：

- Stage 6 必须为 `COMPLETED`，Stage 7 必须为 `ACTIVE`；
- 复用 Stage 6 的后端能力描述、dispatch 与 fallback 策略；
- 复用 Stage 5 的算子语义、容差与 benchmark harness；
- 不修改 Stage 1–6 已有公开 ABI、既有测试和证据；
- 不修改 `questline.json` 或 `.quest/state.json`；
- 不提前实现 Stage 8 的 CI、架构文档或求职交付。

## 3. 本关知识点清单

- PyTorch `torch.export`/FX/TorchScript 或 ONNX 图导出与导入；
- 图节点到编译器 IR/算子的映射；
- 算子覆盖率、fallback 比例与不支持原因统计；
- 图切分（partition）与子图回退；
- INT8 PTQ：校准集、激活/权重 scale、zero-point；
- 对称/非对称量化、per-tensor/per-channel 量化；
- 量化与反量化（quantize/dequantize）及舍入/饱和；
- FP32 vs INT8 的精度指标（最大误差、余弦相似度、Top-1/任务指标）；
- 延迟/吞吐测量与误差来源分析；
- 模型级正确性回归与版本兼容性。

## 4. 工程落点、模块与接口边界

### 4.1 推荐目录

- `mlir/` 或 `frontend/`：框架图导入、节点映射、图切分与 fallback；
- `kernels/` 或 `quant/`：INT8 量化/反量化与融合算子路径；
- `runtime/`：模型级执行、校准与推理入口；
- `tests/` 或 `tests/stage7/`：导入、覆盖、量化、精度与回归测试；
- `stages/stage7/verify.sh`：本关验证入口；
- `stages/stage7/benchmark.py`：精度/延迟测量或显式 fallback 报告入口；
- `evidence/stage7/`：只放本关证据，不覆盖其他关卡。

约束：

- 不修改既有公开 ABI、Stage 5 算子库 API 与数值容差；
- 不改变 Stage 1–6 的既有行为；
- 若依赖（PyTorch/ONNX/ONNX Runtime）缺失，必须实现并明确标注替代输入路径；
- 不能用自造格式声称“真实框架集成”；
- 量化算子必须保留可验证的 scale/zero-point 元数据与反量化语义。

### 4.2 脚本命令行契约

`tools/gate.py` 会执行：

```bash
bash stages/stage7/verify.sh
python3 stages/stage7/benchmark.py --quick --quiet --output evidence/stage7/benchmark.json
```

因此：

- `verify.sh` 必须可从仓库根目录执行，以退出码 0 结束，并输出清晰 PASS 摘要；
- `benchmark.py` 必须支持 `--quick`、`--quiet`、`--output <path>`；
- 必须运行真实 FP32 与 INT8 路径，或显式标注 fallback 并给出静态指标；
- 不依赖网络下载模型；固定小模型/固定输入应可本地复现；
- 脚本不能修改 `.quest/state.json`，不能自动调用 `unlock`。

## 5. 必须完成的交付物

### 5.1 框架输入路径

必须实现至少一个真实框架路径：

1. **PyTorch 路径**：导出/解析至少一个固定小模型（如 MLP 或带 GEMM+激活的
   子图），映射到本项目 IR/算子；
2. **ONNX 路径**：解析 `.onnx` 模型或 ONNX 图结构，映射到 IR/算子；
3. **替代路径（仅当依赖缺失）**：使用仓库内固定图描述（如 Python 字典/JSON）
   驱动同一 IR 与算子路径，但必须在 `design.md` 与 `tests.txt` 中明确标注
   “这是替代路径，不是真实框架集成”。

无论哪条路径，都必须：

- 固定模型与固定输入；
- 输出可检查的 IR 或节点映射记录；
- 与 reference 计算结果对比。

### 5.2 算子覆盖率与 fallback

必须统计并输出：

- 图中总节点数；
- 被编译器支持的节点数与覆盖率；
- fallback 节点数、比例与具体原因；
- 不支持算子的清单及当前处理方式；
- 图切分后的子图边界与执行顺序。

覆盖率必须来自真实图遍历，不能手写虚构数字。

### 5.3 INT8 PTQ

必须实现：

- 校准集（固定输入样本，明确数量与来源）；
- 激活/权重 scale 与 zero-point 的计算与记录；
- 量化（float → int8）与反量化（int8 → float）语义；
- 至少覆盖 **GEMM** 与 **一个融合算子**（如 `matmul + bias + relu` 或
  Softmax/LayerNorm 的量化路径，按能力范围明确说明）；
- 饱和、舍入与边界处理；
- 量化误差与 FP32 结果的对比。

若融合算子无法安全量化，必须记录原因与 fallback，而不是静默跳过。

### 5.4 FP32 vs INT8 精度与延迟

精度方面至少记录：

- 最大绝对误差、最大相对误差/均方误差；
- 余弦相似度或任务指标；
- 是否存在 NaN/Inf 或饱和异常；
- 不同校准样本数/量化配置的对比（如实现多项）。

延迟方面：

- 在真实可执行路径上测量 FP32 与 INT8 延迟/吞吐；
- 有 native 条件时给出真实对比；
- 无硬件/依赖时允许显式 fallback，但不得伪造加速比。

### 5.5 模型级正确性回归

- 固定小模型/固定输入下的输出与 reference 一致（容差内）；
- 量化前后误差在声明范围内；
- 重复运行结果稳定；
- 图解析、切分、fallback 与量化路径均有回归测试。

## 6. 推荐推进顺序（小任务清单）

1. **任务 A**：确认 PyTorch/ONNX 依赖是否可用，冻结输入路径与替代方案；
2. **任务 B**：实现图导入与节点映射；
3. **任务 C**：实现图切分、fallback 与覆盖率统计；
4. **任务 D**：实现校准集与 scale/zero-point 计算；
5. **任务 E**：实现 INT8 GEMM 路径与反量化；
6. **任务 F**：实现一个融合算子的 INT8 路径或记录 fallback 原因；
7. **任务 G**：实现 FP32/INT8 精度对比与模型级回归；
8. **任务 H**：实现 `accuracy.json`、`benchmark.py`（native 或显式 fallback）；
9. **任务 I**：填写 `design.md`、`retrospective.md`，运行 `check` / `unlock`。

## 7. 正确性测试与反例测试

### 7.1 正例测试

- 固定模型/图成功导入并映射到 IR/算子；
- 覆盖率与 fallback 统计与真实图一致；
- 校准、量化、反量化路径数值正确；
- INT8 GEMM 输出与 FP32 在声明容差内；
- 融合算子量化或 fallback 路径明确且可执行；
- FP32/INT8 精度指标与延迟记录完整；
- 模型级输出与 reference 一致；
- 多次运行结果可重复。

### 7.2 反例测试

必须验证以下情况被拒绝或安全处理：

| 反例 | 期望行为 |
|---|---|
| 依赖缺失却声称完成真实框架集成 | 明确标注替代路径，不得声称真实集成 |
| 不支持的算子 | 记录原因并走 fallback，不静默丢弃 |
| 非法图结构/缺失输入 | 返回明确错误 |
| 校准集为空或输入 shape 不匹配 | 拒绝量化 |
| scale 为 0 或非法 zero-point | 拒绝或安全处理，不产生 NaN |
| 量化值越界/饱和 | 按声明策略处理并记录 |
| 融合算子无法安全量化 | 记录原因并 fallback |
| INT8 误差超出声明容差 | 测试失败，不能放行 |
| 无硬件却报告 native 加速比 | 门禁阻断，必须使用 fallback 且加速比为 `null` |

预期被拒绝的测试应打印 `PASS: rejected ...`，不要打印 `FAILED` 或 traceback。

## 8. 指标与证据要求

### 8.1 `accuracy.json` 硬字段

`evidence/stage7/accuracy.json` 必须满足：

```json
{
  "stage": 7,
  "status": "passed",
  "accuracy": {
    "fp32_reference": {},
    "int8": {},
    "operator_coverage": {},
    "fallback": {}
  }
}
```

要求：

- `status` 为 `"passed"`；
- `stage` 为 `7`；
- `accuracy` 为非空对象，包含真实精度、覆盖率与 fallback 指标；
- 不能保留模板占位标记。

### 8.2 `benchmark.json` 硬字段

有真实硬件/依赖时：

```json
{
  "stage": 7,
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

无硬件/依赖时允许显式 fallback：

```json
{
  "stage": 7,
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
    "quantized_operator_count": 0,
    "estimated_bytes_saved": 0
  }
}
```

上面的数值只是字段示意，实际值必须由真实运行或真实静态分析生成。

## 9. 证据文件与最小验收要求

| 证据 | 要求 |
|---|---|
| `evidence/stage7/tests.txt` | `unlock` 自动生成；至少 120 字符；覆盖框架导入、fallback、量化与模型级回归；无失败/traceback |
| `evidence/stage7/accuracy.json` | `status: "passed"`、`stage: 7`、非空 `accuracy`；含 FP32/INT8 精度、覆盖率与 fallback 指标 |
| `evidence/stage7/benchmark.json` | native 或显式 fallback；字段满足门禁；无硬件时加速比为 `null` 且 `static_metrics` 非空 |
| `evidence/stage7/design.md` | 至少 700 字符；说明框架导入、图切分、量化方案、校准集、精度与性能方法 |
| `evidence/stage7/retrospective.md` | 至少 300 字符；记录量化误差来源、fallback 性能损失、框架版本兼容复盘 |

所有证据都必须移除模板占位标记。`tests.txt` 不得手写。

## 10. 严格验收与通关命令

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 7
```

检查为 `READY` 后：

```bash
python3 tools/gate.py unlock --stage 7
python3 tools/gate.py status
```

`unlock` 会运行 `verify.sh` 与测量命令，生成真实 `tests.txt`、
`accuracy.json` 和 `benchmark.json`，并校验所有证据。只有全部通过，
Stage 8 才会变为 `ACTIVE`。

## 11. 常见失败模式

- 没有 PyTorch/ONNX 却声称完成真实框架集成；
- 用自造 JSON 图冒充 PyTorch/ONNX 图，却未标注替代路径；
- 覆盖率/fallback 比例手写，未来自真实图遍历；
- INT8 只做权重、未处理激活，或缺少校准集；
- 缺少 scale/zero-point 记录，无法解释量化误差；
- 只覆盖 GEMM，遗漏融合算子的量化或 fallback 说明；
- 用 FP32 输出代替量化输出，制造“零误差”假象；
- 无硬件却报告 native 加速比；
- `accuracy.json` 的 `accuracy` 为空或保留模板标记；
- 反例测试日志打印 `FAILED`，导致门禁判定失败。

## 12. 本关禁止事项

- 不要修改公开 ABI、既有函数签名或 Stage 1–6 的接口；
- 不要修改 `questline.json` 的阈值、证据路径或关卡配置；
- 不要手工编辑 `.quest/state.json` 或伪造 `tests.txt`；
- 不要伪造框架集成、量化精度或硬件性能；
- 不要在依赖缺失时声称已完成真实框架路径；
- 不要提前实现 Stage 8 的 CI、架构文档或求职交付；
- 不要把 fallback 静态指标写成运行时加速比。

## 13. 给 Stage 8 的接口契约

Stage 7 必须把以下内容冻结并交给 Stage 8：

1. **图导入入口**：受支持框架/替代路径、固定模型与输入、输出格式；
2. **覆盖率与 fallback 报告**：统计方式、不支持算子原因与图切分记录；
3. **量化接口**：校准集、scale/zero-point、量化/反量化与误差指标；
4. **模型级回归**：固定用例、容差与通过标准；
5. **精度/延迟报告入口**：`accuracy.json` 与 `benchmark.json` 的生成方式；
6. **已知限制**：版本兼容、算子支持范围与无硬件时的诚实边界。

## 14. 本关通关检查清单

- [ ] Stage 6 已 `COMPLETED`，Stage 7 当前为 `ACTIVE`；
- [ ] 已实现 PyTorch/ONNX 路径，或在依赖缺失时明确标注替代路径；
- [ ] 算子覆盖率、fallback 比例与不支持原因来自真实统计；
- [ ] INT8 PTQ 包含校准集、scale/zero-point、量化与反量化；
- [ ] INT8 至少覆盖 GEMM 与一个融合算子或明确记录 fallback 原因；
- [ ] FP32 vs INT8 精度与延迟证据完整；
- [ ] 模型级正确性回归通过；
- [ ] `accuracy.json` 与 `benchmark.json` 满足门禁，无伪造加速比；
- [ ] `design.md` 与 `retrospective.md` 已完成并移除模板占位标记；
- [ ] `verify.sh` 与 `benchmark.py` 可在当前主机独立执行；
- [ ] `check --stage 7` 为 READY 后才执行 `unlock --stage 7`。
