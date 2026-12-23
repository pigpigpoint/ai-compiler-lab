# Progress

更新时间：2026-12-23

## 当前状态

- Questline 版本：`1.0.0`
- 当前关卡：Stage 1 `engineering-baseline`（`ACTIVE`）
- 后续关卡：Stage 2–8 全部 `LOCKED`
- 状态文件：`.quest/state.json`（由 `tools/gate.py init-state` 生成）

## 设计与实现状态

- 关卡任务书设计：Stage 1–8 全部完成（8/8），见
  [design/README.md](design/README.md)；
- 工程实现与通关进度：仍为 `0/8`；
- 当前可推进关卡：仅 Stage 1 `ACTIVE`；
- 后续关卡：Stage 2–8 全部 `LOCKED`；
- 重要边界：**任务书设计完成不等于实现、测试、测量或门禁通过，也不代表
  已解锁后续关卡。**

## 关卡进度

| 关卡 | slug | 状态 | 说明 |
|---|---|---|---|
| 1 | `engineering-baseline` | `ACTIVE` | 待实现 `gemm_tiled`、Python 绑定、测试与真实基准 |
| 2 | `ir-mlir-frontend` | `LOCKED` | 任务书已就绪；完成 Stage 1 后解锁 |
| 3 | `graph-optimization-fusion` | `LOCKED` | 任务书已就绪；完成 Stage 2 后解锁 |
| 4 | `lowering-tiling-vectorization` | `LOCKED` | 任务书已就绪；完成 Stage 3 后解锁 |
| 5 | `kernel-library-roofline` | `LOCKED` | 任务书已就绪；完成 Stage 4 后解锁 |
| 6 | `second-backend-triton-or-target` | `LOCKED` | 任务书已就绪；完成 Stage 5 后解锁 |
| 7 | `framework-integration-quantization` | `LOCKED` | 任务书已就绪；完成 Stage 6 后解锁 |
| 8 | `system-integration-career-delivery` | `LOCKED` | 任务书已就绪；完成 Stage 7 后解锁 |

## Stage 1 阻塞项

Stage 1 需要在本地完成以下工作后，门禁才会解锁 Stage 2：

1. 实现 `src/kernels/optimized.cpp` 中的 cache-blocked `gemm_tiled`；
2. 实现 `src/bindings/ai_compiler_lab.py` 中 `gemm_tiled` 的 ctypes 调用；
3. 通过 `reference_kernels`、`python_bindings`、`stage1_gate`、
   `stage1_python_gate`；
4. 运行真实 benchmark 生成 `evidence/stage1/benchmark.json`，满足
   `best_speedup >= 1.1`、`geomean_speedup >= 1.0`、`measurement_mode=native`；
5. 完成 `evidence/stage1/design.md` 与
   `evidence/stage1/retrospective.md`，移除模板标记；
6. 由 `tools/gate.py unlock --stage 1` 自动生成 `evidence/stage1/tests.txt`
   并完成状态转移。

## 下一步

全部关卡的设计已经完成，下一步从当前唯一可执行的
[design/stage1.md](design/stage1.md) 开始学习和实现，然后执行：

```bash
cd /home/wkw/ai-compiler-lab
python3 tools/gate.py check --stage 1
python3 tools/gate.py unlock --stage 1
python3 tools/gate.py status
```

在 Stage 1 通过前，不要实现或解锁 Stage 2。

其余关卡任务书仅供提前阅读和规划，真正推进时仍以
`tools/gate.py status` 显示的 `ACTIVE` 关卡为准。
