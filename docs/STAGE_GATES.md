# Stage Gates：严格顺序解锁与证据规范

## 1. 状态机

关卡状态只有三种：

- `LOCKED`：尚未解锁，不可提交验收。
- `ACTIVE`：当前关卡，只有它可以通过 `unlock` 完成。
- `COMPLETED`：已通过全部门禁，并记录证据摘要。

状态存储在 `.quest/state.json`，带 SHA-256 完整性校验与哈希链式转移日志。
**禁止手工编辑状态文件**。唯一合法的推进方式是：

```bash
python3 tools/gate.py unlock --stage <N>
```

`unlock` 只有在同时满足以下条件时才会成功：

1. 目标关卡是当前 `ACTIVE` 关卡，且之前所有关卡均为 `COMPLETED`；
2. 源码中不存在该关卡禁止的占位实现标记；
3. 关卡声明的测试命令全部以退出码 0 结束；
4. 测量命令以退出码 0 结束，且生成的指标达到阈值；
5. 全部证据文件存在、非模板、满足最小长度/JSON 字段/阈值要求；
6. 重新校验证据无阻塞项。

测试命令的真实输出会写入该关卡的 `tests.txt`，不需要也不应该手工伪造。

## 2. 常用命令

```bash
python3 tools/gate.py status                 # 查看全部关卡状态与阻塞项
python3 tools/gate.py check --stage 1        # 只检查，不修改状态
python3 tools/gate.py unlock --stage 1       # 运行测试与测量，通过后解锁下一关
```

`init-state` 仅用于首次创建状态文件；已存在状态文件时会拒绝覆盖。

## 3. 证据类型与校验

每个关卡在 `questline.json` 中声明证据清单，常见类型：

- `test_log`：真实命令输出，至少 120 字符，不得包含失败项，不得残留模板标记。
- `benchmark`：JSON 性能报告，必须包含状态、测量模式、正确性和比较指标。
- `json`：结构化指标文件，必须含 `status`、`stage` 及指定非空字段。
- `markdown`：设计、复盘、Roofline、架构或简历文档，满足最小字符数。
- `file`：IR 文本或其他文件，满足最小字符数。

所有初始证据文件含有：

```text
TEMPLATE / NOT PASSED
```

只有真实完成对应工作后，才可移除模板标记并填入真实内容。

## 4. Benchmark 证据规则

### 4.1 native 实测模式

当关卡允许且环境具备真实执行能力时，使用：

```json
{
  "status": "passed",
  "measurement_mode": "native",
  "correctness": { "all_passed": true },
  "comparison": {
    "best_speedup": 1.25,
    "geomean_speedup": 1.12,
    "threshold_passed": true
  }
}
```

校验规则：

- `status` 必须为 `passed`；
- `measurement_mode` 必须为 `native`；
- `correctness.all_passed` 必须为真；
- `comparison.best_speedup` 不低于该关 `min_speedup`；
- `comparison.geomean_speedup` 不低于 `1.0`；
- 不允许使用 fallback 模式。

### 4.2 fallback / 静态验证模式

只有 `questline.json` 中 `allow_fallback: true` 的关卡（Stage 4、6、7）才允许：

```json
{
  "status": "passed",
  "measurement_mode": "fallback",
  "fallback": true,
  "static_metrics": {
    "generated_ir_lines": 321,
    "target": "static-only"
  },
  "correctness": { "all_passed": true },
  "comparison": {
    "best_speedup": null,
    "geomean_speedup": null
  }
}
```

强制规则：

- `measurement_mode` 只能取 `static`、`fallback` 或 `unavailable`；
- 必须显式设置 `fallback: true`；
- `static_metrics` 必须是非空对象；
- `best_speedup` 与 `geomean_speedup` 必须为 `null`；
- **禁止在 fallback 模式声明任何运行时加速比**；
- 必须在设计/复盘文档中说明缺失的硬件、工具链或依赖，以及替代验证方法。

## 5. 禁止事项

- 禁止手工编辑 `.quest/state.json` 或伪造转移记录；
- 禁止把模板占位符保留为“已通过”；
- 禁止编造 GPU、RVV、SVE2、PTX 或目标硬件性能数据；
- 禁止把静态代码生成指标写成实测加速比；
- 禁止修改公开函数签名或 ABI 来规避验收测试；
- 禁止跳过前面的 LOCKED 关卡。

## 6. 当前环境影响

当前机器缺少 GPU、MLIR、Triton、PyTorch/ONNX 以及 RISC-V/AArch64 工具链。
因此：

- Stage 1、2、3、5、8 必须提供本机真实可执行证据；
- Stage 4 的主机 Lowering 路径尽量实测，目标相关部分可显式 fallback；
- Stage 6、7 若无法安装/运行目标依赖，必须按 fallback 规范提交；
- 任何关于此芯科技官方 JD 的表述都必须谨慎，不得编造原文或条款。
