# Evidence Directory

本目录保存每个关卡的可审计证据。所有初始文件都是模板，含：

```text
TEMPLATE / NOT PASSED
```

## 规则

1. 只有真实完成对应工作后，才能替换模板内容并移除模板标记；
2. `tests.txt` 由 `python3 tools/gate.py unlock --stage N` 自动生成，不应手工
   伪造；
3. `benchmark.json` 由对应基准脚本生成，必须包含真实环境与测量模式；
4. 设计、复盘、Roofline、架构与简历文档必须基于实际代码和实测结果；
5. 没有目标硬件或依赖时，只能使用显式 fallback：
   - `measurement_mode` 为 `static` / `fallback` / `unavailable`；
   - `fallback: true`；
   - `static_metrics` 非空；
   - `comparison.best_speedup` 与 `comparison.geomean_speedup` 为 `null`。

## 目录

```text
evidence/
├── stage1/    # C++/Python 基线、绑定与 GEMM 优化
├── stage2/    # IR、Dialect、Verifier 与 Pass
├── stage3/    # 图优化与融合
├── stage4/    # Lowering、Tiling、向量化与 Bufferization
├── stage5/    # 算子库与 Roofline
├── stage6/    # 第二后端 / Triton / 目标代码
├── stage7/    # 框架集成与 INT8 量化
└── stage8/    # 系统集成与求职交付
```

每关的精确证据清单和阈值以 `questline.json` 为准。
