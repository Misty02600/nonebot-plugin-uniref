# PLAN-0001：收敛 `ref_to_target` 的路由与失败语义

| 状态 | 优先级 | 完成日期 |
| --- | --- | --- |
| 已完成 | 高 | 2026-08-30 |

## 完成结果

`Ref` 继续表示可持久化身份，`Target` 继续表示运行时投递地址；`ref_to_target()` 仍是同步的部分转换。
本计划完成了两个公开边界：

1. 显式传入 `bot` 后，Target 严格绑定同一逻辑 Bot，不再在该 Bot 离线时回退到其他账号；
2. `TargetUnavailableError` 成为 Alconna `SerializeFailed` 的精确子类，业务可以统一捕获转换与发送准备失败。

没有增加公开路由模型、Provider、Registry、在线 Bot 查询或 Target 持久化格式，也没有改变 Ref、namespace、
codec 或公开函数签名。

## 最终行为

### Bot 选择

| 调用 | 转换阶段 | 发送阶段 |
| --- | --- | --- |
| `ref_to_target(ref)` | 只从 Ref 构造地址与候选资格，不查询在线 Bot | Alconna 可在所有满足 Ref authority 的在线 Bot 中选择 |
| `ref_to_target(ref, bot=A)` | 同步校验 A 的 Adapter、产品空间和 Ref authority；不检查 A 是否在线 | 只允许 A 或与 A 具有相同已验证 Adapter/产品及 `self_id` 的重连实例 A′；不得回退到 B |

显式 Bot 只把 Adapter、`self_id` 与现有 platform 条件交给运行时 selector，不捕获 Bot 对象，也不写入 Ref。
严格 Target 保持 `self_id=None`，避免 Alconna 的 `self_id` 快速路径绕过 selector 或在失败后降级。

`target.send(..., bot=B)` 是 Alconna 的显式 override，会绕过 Target selector，不属于 UniRef 的路由保证。

### 平台结果

| 路径 | 完成行为 |
| --- | --- |
| QQClient、Telegram、Discord | 显式 Bot 由私有 selector 按 Adapter 与 `self_id` 严格绑定；省略 Bot 的自动路由不变 |
| QQAPI | 继续使用既有 QQ Adapter、QQAPI scope 与 AppID 组合 selector；生产代码无需修改 |
| 飞书用户、private Scene | 继续按 Ref 中的 AppID 限定国内飞书应用 |
| 飞书 group Scene | 省略 Bot 时仍允许兼容应用；显式 A 时只允许同 AppID 的 A/A′ |

飞书群的 AppID 只约束本次 Target，不进入 `SceneRef`。Target 仍是运行时派生物，应持久化 Ref 并在发送前
重新调用 `ref_to_target()`。

### 失败边界

| 阶段 | 情况 | 对外行为 |
| --- | --- | --- |
| Ref 提取 | 当前上下文不足以生成稳定 Ref | `RefUnavailableError`；与 Target 异常体系无关 |
| Target 输入 | 参数不是 `UserRef` / `SceneRef` | `TypeError` |
| Target 转换 | Ref 不可发送、形状未支持或显式 Bot 不兼容 | `TargetUnavailableError`，同时也是 `SerializeFailed` |
| Target 转换 | 显式 Bot 当前离线或未注册 | 仍返回严格绑定 Target，不查询在线状态 |
| 发送准备 | 没有符合 selector 的在线 Bot | Alconna 正常发送链抛出 `SerializeFailed` |
| 平台发送 | Bot 无权限、未入群、目标失效或平台拒绝 | 保留 Adapter / 平台异常 |

QQAPI 群成员、Discord Guild/Category/Voice 和尚未验证的形状仍可作为合法 Ref 存储，但不能转换为当前支持的
Target。

## 实现位置

- `src/nonebot_plugin_uniref/alconna.py`：异常继承与通用精确 Bot selector。
- `src/nonebot_plugin_uniref/_platforms/feishu.py`：飞书群显式 AppID 约束。
- `tests/test_target.py`：通用绑定、异常层级与正常发送失败边界。
- `tests/platforms/test_feishu_target.py`：飞书群自动与显式应用选择。
- README、架构概览、平台支持矩阵与 ADR-0004：同步公开行为和落实状态。

## 验证

- 聚焦测试：`62 passed`。
- 完整测试：`137 passed`。
- Ruff 规则：通过。
- Ruff 格式：45 个 Python 文件均已格式化。
- basedpyright：`0 errors, 0 warnings, 0 notes`。
- `git diff --check`：通过。

测试覆盖同账号重连、不同账号、同 ID 错误 Adapter、飞书群显式应用、QQAPI 既有 authority、不兼容 Ref/Bot，
以及正常 `UniMessage.send()` 在没有候选 Bot 时的 `SerializeFailed`。没有复制逐平台 registry 矩阵，也没有
模拟不经过 UniRef 改写的平台 API 拒绝。

## 相关文档

- [ADR-0004：Ref 到 Target 的转换](../../adr/0004-derive-alconna-targets-from-refs.md)
- [ADR-0005：按实体选择最小稳定命名空间](../../adr/0005-use-minimal-per-entity-identity-namespaces.md)
- [ADR-0009：将 Alconna 设为核心依赖](../../adr/0009-make-alconna-a-core-dependency.md)
- [架构概览](../../architecture/overview.md)
- [平台支持矩阵](../../architecture/platform-support.md)
