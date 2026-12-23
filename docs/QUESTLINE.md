# Questline：社招能力地图与八关主线

## 1. 目标与声明

本主线用于 AI 编译器工程师社招准备，把“编译器 + 加速库 + 性能工程 +
系统集成”的能力拆成 8 个必须依次通关的工程关卡。

**招聘声明**：本项目没有取得可靠、可公开引用的此芯科技正式 JD 原文。
下面的能力项是基于通用 AI 编译器 / 算子加速库 / 推理框架集成岗位的常见要求
做的能力映射，不代表此芯科技的官方招聘条款。投递前请以官方招聘渠道的
最新 JD 为准。

## 2. 社招需要什么技术栈

### 2.1 工程基础

- C++17：RAII、移动语义、模板基础、ABI 边界、内存布局、错误处理
- CMake：目标、依赖、编译选项、CTest
- Python：标准库、ctypes / C ABI、测试、基准脚本
- 调试与质量：断言、边界测试、sanitizer、可复现日志

### 2.2 编译器 IR 与图优化

- IR 基础：SSA、类型、形状、操作语义、属性、Region/Block
- MLIR 或等价体系：Dialect、Operation、Verifier、Canonicalizer、Pass
- 图优化：常量折叠、DCE、CSE、布局传播、算子融合及合法性判断
- 表达能力：matmul、add、relu、softmax、conv2d 等常见算子

### 2.3 Lowering 与代码生成

- Legalization / Conversion Pattern
- Tiling、循环顺序、双缓冲、向量化 / SIMD
- Bufferization、workspace 分配与生命周期
- 目标表示：LLVM IR、目标汇编、PTX、RVV / SVE2 等

### 2.4 算子库与性能工程

- 高性能 GEMM：分块、微内核、寄存器分块、缓存局部性
- 融合算子：Softmax / LayerNorm 的数值稳定实现
- 实验方法：正确性 oracle、benchmark 设计、消融实验、重复测量
- Roofline：算术强度、带宽上限、算力上限、launch/调度开销

### 2.5 后端与框架

- GPU / Triton 或第二硬件后端
- PyTorch / ONNX 图导出、导入、算子覆盖、图切分与 fallback
- INT8 PTQ：校准、量化/反量化、精度与延迟联合评估

### 2.6 交付能力

- 一键构建/测试/基准、CI 门禁
- 架构文档、性能报告、指标可追溯
- 能把项目讲成“问题—方案—指标—取舍”的面试故事

## 3. 八关主线

| 关卡 | slug | 主题 | 核心交付 |
|---|---|---|---|
| 1 | `engineering-baseline` | C++/Python 工程基线、绑定与 GEMM 优化 | cache-blocked `gemm_tiled`、完整测试、真实加速证据 |
| 2 | `ir-mlir-frontend` | 图 IR、自定义 Dialect、Verifier 与基础 Pass | IR 定义、Verifier、导入器、优化 Pass、IR 指标 |
| 3 | `graph-optimization-fusion` | 图优化、算子融合与收益分析 | 常量折叠/DCE/CSE、matmul+bias+relu 融合、实测收益 |
| 4 | `lowering-tiling-vectorization` | Lowering、Tiling、向量化、Bufferization | Lowering 路径、调度实验、代码生成或诚实 fallback |
| 5 | `kernel-library-roofline` | 加速库、手写算子优化与 Roofline | 算子库、compiler vs handwritten、消融实验、Roofline |
| 6 | `second-backend-triton-or-target` | Triton/GPU 或第二硬件后端 | 第二后端路径、autotune/代码生成、IR/PTX/Assembly 分析 |
| 7 | `framework-integration-quantization` | 框架集成、算子覆盖率与 INT8 量化 | PyTorch/ONNX 路径、覆盖率、INT8 PTQ、精度/性能 |
| 8 | `system-integration-career-delivery` | 系统集成、性能工程与求职交付 | v1.0、一键入口、CI、架构文档、项目故事与简历 |

每关的具体交付物、证据文件、命令和阈值定义在 `questline.json` 中，门禁
实现位于 `tools/gate.py`。

## 4. 建议的学习与推进节奏

每关严格按以下循环推进，不跳关：

1. **读任务书**：确认公开接口、边界语义、证据清单和阈值。
2. **写设计**：先写清楚数据布局、算法、失败路径和测量方法。
3. **实现**：小步提交，先保证正确性，再优化。
4. **验证**：运行目标测试与边界测试，保留完整命令输出。
5. **测量**：用仓库脚本生成真实 JSON，记录环境与原始数据。
6. **复盘**：解释结果、失败实验、限制和下一关契约。
7. **过门禁**：`check` 无阻塞后执行 `unlock`，才进入下一关。

建议节奏（按业余时间估算，可按个人基础调整）：

| 关卡 | 建议投入 | 重点 |
|---|---|---|
| 1 | 3–5 天 | C++/Python 工程与 GEMM 性能基本功 |
| 2 | 1–2 周 | IR / Verifier / Pass 设计与测试 |
| 3 | 1–2 周 | 图优化正确性与融合收益 |
| 4 | 1–2 周 | Lowering、内存规划与调度 |
| 5 | 1–2 周 | 微内核、消融与 Roofline |
| 6 | 1–2 周 | 第二后端与目标代码分析 |
| 7 | 1–2 周 | 框架图与量化全链路 |
| 8 | 1 周 | 系统收口、文档与面试表达 |

## 5. 硬件与依赖缺失时的诚实路线

如果本机没有 GPU、MLIR、Triton、PyTorch/ONNX 或 RISC-V/AArch64 工具链：

- 仍然完成接口、IR、测试与可执行的主机路径；
- 对无法真实运行的部分，明确标记 fallback；
- 只报告可验证的静态指标（代码生成 IR 行数、指令数、覆盖率等）；
- 在证据中写明环境限制，绝不编造目标硬件性能。

具体 fallback 字段规则见 [STAGE_GATES.md](STAGE_GATES.md)。
