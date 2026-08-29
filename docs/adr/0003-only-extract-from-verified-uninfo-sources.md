# ADR-0003：v0.1 只从已验证的 Uninfo 来源提取 Ref

## 状态

已采纳

## 日期

2026-08-17

## 当时遇到了什么

原型中的 `_resolve_scope` 会直接接受大多数 `SupportScope`。这会把“Uninfo 能识别平台”误当成“该 Adapter
提供的 ID 已经满足 UniRef 持久化相等性”。同一个 scope 还可能来自原生 Adapter、Satori、OneBot V12 或
其他兼容层，仅凭 scope 名称无法证明它们产生兼容 ID。

v0.1 需要先支持少量容易验证的来源，并让其他来源以后可以安全地增量加入。

## 最后决定

`get_user_ref` 和 `get_scene_ref` 只接受明确列入支持矩阵的 `(session.adapter, session.scope)` 组合。v0.1
首批接受：

- `OneBot V11` × `QQClient`；
- `Telegram` × `Telegram`；
- `Discord` × `Discord`。

其他组合默认抛出 `ValueError`。即使 scope 与已支持平台同名，经 Satori、OneBot V12 或其他 Adapter 提供时
也不自动继承支持状态。以后核对出兼容来源可以增加内部组合和测试，不改变 Ref 字段或 codec。

这个限制只作用于从事件自动提取；直接构造 Ref 和 codec 不检查平台白名单。

## 为什么这样选

- Ref 不保存 Adapter，所以接受新来源本身就是一项跨 Adapter ID 兼容承诺。
- 默认拒绝不会产生可能碰撞、之后又必须迁移的持久化键。
- 三个首批来源覆盖平台全局 ID、QQ 协议账号/群号和 parent-local topic 三种基础形状。
- 内部组合表足以承载当前规则；v0.1 不需要公开 Provider 或 Resolver。

## 没有采用的方案

- 不再直接接受所有非占位 `SupportScope`。
- 不把相同 scope 的所有 Adapter 默认视为兼容。
- 不在首批支持中处理 QQAPI authority、Satori platform 映射或 OneBot V12 动态 platform。

## 带来的影响

- 有利：支持承诺可审计、默认失败安全，新增平台不会改变核心数据模型。
- 代价：Uninfo 已支持的一些 Adapter 暂时无法自动生成 UniRef。
- 风险：首批来源仍需增加真实事件 fixture，确认实际 Session 与源码审计一致。

## 落实与确认

- 实施情况：已落实；私有支持集合验证 Adapter 与 scope 的精确组合。
- 自动化验证：覆盖三个已支持来源、相同 scope 的未验证来源、错误组合、Telegram topic 和多 Bot QQ 用户。

## 相关文档

- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)扩展了首批来源：
  来源组合通过验证后，User 与 Scene 仍可分别支持或拒绝。
- [平台提取支持矩阵](../architecture/platform-support.md)
- [项目边界与公开契约](../architecture/overview.md)
- [ADR-0001：v0.1 采用最小实体 Ref 协议](0001-adopt-minimal-entity-ref-protocol.md)
- [ADR-0002：由 UniRef 从 Uninfo 事实生成持久化身份](0002-generate-persistent-identity-from-uninfo-facts.md)
