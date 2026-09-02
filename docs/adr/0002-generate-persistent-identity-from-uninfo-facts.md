# ADR-0002：由 UniRef 从 Uninfo 事实生成持久化身份

## 状态

已采纳

## 日期

2026-08-16

## 当时遇到了什么

Uninfo 的 `Session`、`User` 和 `Scene` 面向当前事件，统一了不同 Adapter 提供的运行时资料。UniRef 的 Ref
会被业务插件长期保存，因此还必须保证相同字段确实表示同一实体，且不能把父级内局部 ID 误当成平台范围内
唯一的 ID。

直接复制 `session.scene.id` 对多数平台足够，但不是普遍成立。例如 Uninfo 当前把 Telegram topic 表示为
`Scene(id=message_thread_id, parent=Scene(id=chat_id))`；topic ID 只在所属 chat 内有意义。若 UniRef 丢弃
parent 后仍直接保存裸 topic ID，不同 chat 的 topic 可能得到相同 `SceneRef`。

## 最后决定

Uninfo 继续负责把 Adapter 事件整理成统一的运行时事实；UniRef 负责判断这些事实能否形成可持久化身份，
并在必要时执行最小的平台语义转换。这是一层持久化身份适配，不是复制或替代 Uninfo 的事件提取。

`SceneRef` 保持 `scope`、`type`、`id` 三个字段，不增加 `parent_id`。其中 `id` 表示在对应 `scope` 和
`type` 下完整、规范的场景标识，未必逐字等于 `session.scene.id`。parent、guild 和 path 仍属于可变化的
运行时拓扑资料，不成为所有平台共同的身份字段。

提取层必须遵守以下规则：

1. 已能证明原始场景 ID 在 Ref 范围内唯一时，可以直接使用；
2. 原始 ID 只在父级内唯一时，应由平台规则组合出一个完整的 opaque ID；
3. 尚未确定稳定组合格式或缺少必要信息时，显式拒绝生成 Ref，不能静默产生可能碰撞的值。

v0.1 尚未为 Telegram topic 定义持久化组合格式，因此 `get_scene_ref` 对该场景显式失败。普通 Telegram
群聊以及 Discord 等使用全局唯一频道 ID 的父子场景不受影响。

## 为什么这样选

- Uninfo 仍是跨 Adapter 运行时信息的统一来源，UniRef 不重复维护用户、成员或场景资料提取。
- 持久化相等性比一次事件内的场景导航要求更强，需要由消费这些事实的 UniRef 明确承担。
- 不把 parent 放进通用 Ref，可以避免频道移动父级后身份随拓扑改变，也不强迫全局唯一 ID 的平台保存冗余字段。
- 先拒绝无法证明安全的形状，可以在以后按平台增量增加规则，而不会提前固化有碰撞风险的 v1 编码。

## 没有采用的方案

- 不让 `SceneRef` 递归保存 parent，也不增加可选 `parent_id`。
- 不假设所有 `Uninfo.Scene.id` 都已经是可直接持久化的完整身份。
- v0.1 不公开 Provider 或 Resolver 扩展 API；目前的规则数量不足以证明该抽象的稳定形状。
- 不在本次决定中为 Telegram topic 发明未经验证的复合 ID grammar。

## 带来的影响

- 有利：Ref 形状保持简单，运行时拓扑与持久化身份的职责清晰，已支持平台可以逐步增加安全规则。
- 代价：某些 Uninfo 能表示的事件场景暂时不能生成 UniRef；调用者会收到 `ValueError`。
- 风险：每个新增平台仍需验证其 ID 唯一性；错误的平台规则会成为持久化兼容问题。

## 落实与确认

- 实施情况：已为当前确认的 Telegram topic 风险落实私有提取规则；其他平台仍按发布前验证清单逐步核对。
- 自动化验证：覆盖 Telegram topic 显式失败、普通 Telegram 群聊保持可用，以及 Discord 频道的 parent
  变化不改变 `SceneRef`。

## 相关文档

- [ADR-0006：采用无前缀、无版本的稳定 Ref 编码](0006-adopt-stable-unversioned-ref-encoding.md)替代了本文
  对 versioned codec 的历史表述；“证据不足时拒绝生成 Ref”的决定保持有效。
- [ADR-0001：v0.1 采用最小实体 Ref 协议](0001-adopt-minimal-entity-ref-protocol.md)
- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)部分替代了
  本文的 per-entity namespace 规则；[ADR-0010](0010-use-stable-namespaces-and-complete-entity-ids.md)
  曾采用本文把 parent-local 坐标编入完整 Scene ID 的方向，随后由
  [ADR-0012](0012-put-local-id-scope-in-namespace.md)改为用 namespace 表达局部 ID 的有效范围。证据不足时
  拒绝生成 Ref 的原则保持有效。
- [项目边界与公开契约](../architecture/overview.md)
- [Uninfo `scene_path` 与可持久化场景身份的边界](../architecture/scene-path-and-durable-identity.md)
