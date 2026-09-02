# ADR-0005：以 namespace 表达按实体解析的最小相等域

## 状态

已采纳

## 日期

2026-08-29

## 当时遇到了什么

Uninfo 的 `Session.scope` 适合标识运行时平台，却不一定等于持久化 ID 的相等范围。同一个 Session 中，
User 和 Scene 还可能来自不同 ID family：例如 QQ 群成员按 App 与群限定，群 Scene 只按 App 限定。如果
整段 Session 共用一个 scope，或者把所有平台字段都塞进 Ref，就会产生错误相等或重复维度。

## 最后决定

1. 公开值对象使用 `UserRef(namespace, id)` 与 `SceneRef(namespace, type, id)`；`namespace` 表示哪些 ID
   可以直接比较，不保留含义容易混淆的 `.scope` 别名。
2. 自动提取先验证来源，再分别解析 User 与 Scene。一个实体可成功、另一个实体可因证据不足而失败，两者
   不要求共用 namespace。
3. namespace 只保存不能从 Ref kind、`SceneRef.type` 或 `Ref.id` 推导出的相等维度，例如 ID family、
   AppID、租户、实例或局部场景 authority。真正被引用的对象 ID 始终只放在 `Ref.id`。
4. 调用方可以保存、显示和整体比较 namespace，但不应拆分或自行拼接其内部组件。当前平台值由
   [平台支持矩阵](../architecture/platform-support.md)维护并由测试固定。
5. 证据不足时拒绝生成 Ref。平台规则先保持私有，不提前公开 Provider、Registry 或结构化 Namespace API。

## 为什么这样选

- Ref 的首要职责是稳定比较；每个 namespace 组件都应能回答“删掉后会错误合并哪些 Ref”。
- 同一真人在不同 namespace 中可以拥有不同 UserRef，这比假设不存在的跨平台或跨场景主键更安全。
- Ref kind 和 Scene type 各自只有一个表达位置，持久化协议与 Target 路由不需要维护重复标签。
- 字符串 namespace 保持值对象最小，同时允许平台按证据增量加入必要 authority。

## 带来的影响

- 同一个 Session 的 UserRef 与 SceneRef 可以使用不同 namespace。
- 新增平台必须说明每个 namespace 组件改变了哪项相等边界，并分别测试成功与拒绝路径。
- 身份可持久化不等于可发送；`to_target()` 仍可明确拒绝某些合法 Ref。
- 平台具体 namespace 的演进记录放在当前架构和测试，不再为每个 Adapter 或字段顺序单独创建 ADR。

## 落实与确认

- 实现位置：`src/nonebot_plugin_uniref/refs.py` 与 `_platforms/`。
- 自动化验证：Ref 相等性、QQAPI/飞书 namespace、跨 App/群/Guild 隔离、来源拒绝和 Target 路由。

## 替代与扩展关系

- 部分替代 [ADR-0001](0001-adopt-minimal-entity-ref-protocol.md) 中公开字段名 `scope` 的决定；最小值对象、
  后端中立和 Bot 不默认参与相等性的原则不变。
- 部分替代 [ADR-0002](0002-generate-persistent-identity-from-uninfo-facts.md) 把 parent-local authority
  编入完整 Scene ID 的具体做法；扩展
  [ADR-0003](0003-only-extract-from-verified-uninfo-sources.md)：持久化适配按实体运行，并继续默认拒绝未验证来源。
- [ADR-0010](0010-use-stable-namespaces-and-complete-entity-ids.md) 曾替代本文第 3 项中把具体父实体 authority
  放入 namespace 的字段放置规则；[ADR-0012](0012-put-local-id-scope-in-namespace.md)随后恢复并明确：只有
  限定局部 ID 有效范围的具体作用域进入 namespace。其余 per-entity namespace 与来源验证原则继续有效。
