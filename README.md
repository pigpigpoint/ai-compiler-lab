# AI Compiler Lab

一个本地优先、严格顺序解锁的 AI 编译器与加速库工程闯关项目，用于系统准备
AI 编译器工程师社招面试，并沉淀可公开展示的工程作品。

> 说明：本项目面向通用 AI 编译器 / 加速库岗位能力进行拆解和训练。
> 当前未取得可靠、可公开引用的此芯科技（CIX）正式职位描述（JD），
> 因此本仓库中的能力映射不是此芯科技官方 JD 原文或招聘承诺，请以官方招聘
> 渠道的最新信息为准。

## 当前状态

| 关卡 | slug | 状态 |
|---|---|---|
| Stage 1 | `engineering-baseline` | `ACTIVE` |
| Stage 2 | `ir-mlir-frontend` | `LOCKED` |
| Stage 3 | `graph-optimization-fusion` | `LOCKED` |
| Stage 4 | `lowering-tiling-vectorization` | `LOCKED` |
| Stage 5 | `kernel-library-roofline` | `LOCKED` |
| Stage 6 | `second-backend-triton-or-target` | `LOCKED` |
| Stage 7 | `framework-integration-quantization` | `LOCKED` |
| Stage 8 | `system-integration-career-delivery` | `LOCKED` |

> 设计与实现状态：Stage 1–8 全部任务书已设计完成（8/8），但当前工程进度
> 仍为 `0/8`；Stage 1 为 `ACTIVE`，Stage 2–8 为 `LOCKED`。设计完成不等于
> 实现完成、通过门禁或已经解锁，后续仍需按顺序逐关实现和验收。

严格顺序规则：只有当前 `ACTIVE` 关卡通过真实构建、真实测试、真实测量与证据
校验后，`tools/gate.py unlock` 才会把下一关从 `LOCKED` 解锁为 `ACTIVE`。
不得手工编辑 `.quest/state.json` 绕过门禁。

## 项目定位

- **本地优先**：不依赖 GPU、MLIR、Triton、PyTorch 或 ONNX 才能开始。
  缺失依赖时必须使用显式 fallback，并如实记录限制。
- **证据驱动**：每个阶段都必须提交测试日志、量化指标、设计文档和复盘。
  禁止伪造硬件、工具链或性能数据。
- **工程闭环**：从 C++/Python 工程基线，逐步推进到 IR、图优化、Lowering、
  算子库、第二后端、框架集成与最终求职交付。
- **可开源**：仓库当前仅保存在本地，尚未初始化 Git、未创建 `LICENSE`、
  未提交或推送；后续由作者自行推送到 GitHub。

## 社招技术栈映射

本项目覆盖 AI 编译器 / 加速库社招常见能力项：

1. **C++17、CMake、Python、C ABI / ctypes**
   - 共享库构建、错误码、边界语义、Python 绑定与测试。
2. **IR、MLIR、TVM、Triton**
   - 类型/形状系统、Dialect 或等价 IR、Verifier、Pass Pipeline。
3. **图优化**
   - 常量折叠、DCE、CSE、布局传播、算子融合与合法性分析。
4. **Lowering 与代码生成**
   - Legalization、Conversion Pattern、Tiling、Vectorization、Bufferization、
     workspace 生命周期与调度实验。
5. **加速库与性能工程**
   - GEMM、Softmax、LayerNorm、微内核、消融实验、Roofline 与瓶颈分析。
6. **多后端与目标架构**
   - Triton/GPU 或 RVV/SVE2/LLVM 第二后端；无硬件时只做静态验证。
7. **框架集成与量化**
   - PyTorch/ONNX 图导入、算子覆盖率、图切分、INT8 PTQ 与精度评估。
8. **系统交付**
   - 一键构建/测试/基准、CI、架构文档、性能报告、项目故事与简历条目。

详细拆解见 [docs/QUESTLINE.md](docs/QUESTLINE.md)。

## 目录结构

```text
ai-compiler-lab/
├── CMakeLists.txt
├── VERSION
├── questline.json              # 8 关配置、交付物与验收阈值
├── tools/gate.py               # 状态机、检查、测试/测量与解锁门禁
├── include/ai_compiler_lab/    # C++ 与 C ABI 头文件
├── src/
│   ├── kernels/                # 参考实现与待优化的 gemm_tiled
│   └── bindings/               # C ABI 导出与 Python ctypes 绑定
├── tests/                      # C++ 与 Python 测试
├── benchmarks/                 # C++ / Python 基准入口
├── stages/                     # Stage 2–8 的验证与测量入口
├── evidence/                   # 每关测试、指标、设计与复盘证据
└── docs/                       # 关卡说明、门禁规则、进度与任务书
```

## 快速开始

```bash
cd /home/wkw/ai-compiler-lab

# 1. 查看状态
python3 tools/gate.py status

# 2. 构建
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j

# 3. 运行课程基线测试（应通过）
ctest --test-dir build --output-on-failure -R "^(reference_kernels|python_bindings)$"

# 4. 检查当前关卡阻塞项
python3 tools/gate.py check --stage 1

# 5. 运行第一阶段基准（实现完成后）
python3 benchmarks/bench_kernels.py --quick --min-speedup 1.1 --quiet \
  --output evidence/stage1/benchmark.json

# 6. 通过门禁并解锁下一关
python3 tools/gate.py unlock --stage 1
```

`stage1_gate` 与 `stage1_python_gate` 在实现完成前失败是预期行为；它们正是
第一关的验收门禁。

## 当前环境限制

本机已确认具备：

- Linux x86_64，AMD Ryzen 9 5900X（AVX2），24 逻辑线程
- `g++ 13.3.0`、`cmake 3.28.3`、`python3 3.12.3`
- 标准 C++17 / Python 标准库

本机缺失：

- NVIDIA GPU、CUDA / PTX 工具链
- Triton、PyTorch、ONNX、ONNX Runtime
- MLIR / LLVM 项目工具（仅有 `llc` 等少量 LLVM 组件）
- RISC-V / AArch64 交叉工具链与 QEMU

因此 Stage 4、6、7 在缺少目标硬件或依赖时只能采用显式 fallback：在报告中
标记 `fallback=true`，给出非空 `static_metrics`，并将运行时加速比设为
`null`。不得把静态指标伪装成实测加速比。

## 严格门禁与文档

- [docs/QUESTLINE.md](docs/QUESTLINE.md)：8 关主线、能力映射与学习路线
- [docs/STAGE_GATES.md](docs/STAGE_GATES.md)：门禁机制、证据规范与 fallback 规则
- [docs/PROGRESS.md](docs/PROGRESS.md)：当前进度与下一步
- [docs/design/README.md](docs/design/README.md)：Stage 1–8 任务书总览、解锁规则与统一学习循环
- [evidence/README.md](evidence/README.md)：证据目录说明

### 关卡任务书

| 关卡 | 任务书 | 当前状态 |
|---|---|---|
| Stage 1 | [docs/design/stage1.md](docs/design/stage1.md) | `ACTIVE` |
| Stage 2 | [docs/design/stage2.md](docs/design/stage2.md) | `LOCKED` |
| Stage 3 | [docs/design/stage3.md](docs/design/stage3.md) | `LOCKED` |
| Stage 4 | [docs/design/stage4.md](docs/design/stage4.md) | `LOCKED` |
| Stage 5 | [docs/design/stage5.md](docs/design/stage5.md) | `LOCKED` |
| Stage 6 | [docs/design/stage6.md](docs/design/stage6.md) | `LOCKED` |
| Stage 7 | [docs/design/stage7.md](docs/design/stage7.md) | `LOCKED` |
| Stage 8 | [docs/design/stage8.md](docs/design/stage8.md) | `LOCKED` |

任务书可以提前阅读，但实现与解锁必须严格按当前 `ACTIVE` 关卡推进。

## 开源前检查

在推送到 GitHub 之前，请由作者自行完成：

- 决定并添加 `LICENSE`
- 初始化 Git 仓库并提交代码
- 检查示例数据、路径与主机信息是否适合公开
- 用 `tools/gate.py status` 确认真实通关状态与已生成证据一致

本仓库初始化过程不会替作者执行任何 Git 操作。
