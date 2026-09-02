# ADR-0010：以稳定 namespace 配合完整规范 ID

## 状态

已替代

## 日期

2026-08-31

## 当时遇到了什么

一个 parent-local ID 可以用两种同样不碰撞的方式保存：把 parent 当作动态 namespace，或把 parent 与局部 ID
组合成完整 ID。若两种方式按平台临时选择，`namespace` 与 `id` 的边界就会被实现便利决定；Telegram
Topic、QQ 群成员和 QQ 频道用户也会形成不同的字段惯例，调用方无法稳定理解直接构造与 codec 中的值。

UniRef 还需要从同一上下文构造其他用户、其他场景和直接 parent Scene。字段边界必须先说明哪个值选择 ID
解释器，哪个值定位实际实体，不能由某次 parent 转换是否少一个分支反推。

## 最后决定

1. `namespace` 选择 ID 的产品空间、稳定签发 authority 与 ID family。AppID、租户或部署实例可以进入
   namespace；被引用实体及其祖先的对象 ID 不进入 namespace。
2. `Ref.id` 保存该 namespace 下完整、规范的实体 ID。局部 ID 需要父实体才能消歧时，把必要父坐标与
   局部 ID 组合成带严格 parser 的平台私有格式；纯拓扑 parent 不进入 `id`。
3. Ref kind 与 `SceneRef.type` 继续各自只表达一次。UserRef 没有 type 字段，因此 QQ C2C、群成员与频道用户
   的 ID family 仍由 namespace 中的 `c2c`、`group`、`guild` 区分。
4. `RefContext.build_user_ref(id)` / `.build_scene_ref(id)` 接受当前 family 中调用方掌握的局部 ID，可以
   利用绑定上下文生成完整 `Ref.id`；公开 API 不承诺传入字符串与返回 Ref 的 `id` 逐字相等。
5. 当前复合 ID 固定为：Telegram Topic 的 `<chat_id>:<message_thread_id>`、QQ 群成员的
   `<group_openid>:<member_openid>`、QQ 频道用户的 `<guild_id>:<user_id>`。外层 codec 仍把整个 id 作为一个
   字段规范百分号编码。
6. 对外模型仍然只有 Ref 及其 `namespace`、`id`、可选 `type` 字段。复合格式是 `id` 的公开持久化值格式，
   不是另一种公开实体；平台构造器与 parser 保持私有。

## 为什么这样选

- namespace 保持为可枚举的解释器与 authority，而不是为每个群、Chat 或 Guild 产生新的动态变体。
- 完整 ID 在解码后仍把必要实体坐标集中在 `id`，Target 与 parent 逻辑不必从 namespace 中提取对象坐标。
- QQ 群成员与频道用户依然分别按群和 Guild 隔离；坐标移动到 id 不改变 Ref 的整体相等结果。
- 平台规则可以继续接收方便的局部 ID，同时底层值对象始终保存可独立持久化的完整 ID。

## 没有采用的方案

- 不把稳定 parent authority 统一放进动态 namespace。该方案同样能避免碰撞，但会让 namespace 同时承担
  ID family 和实体路径两种职责。
- 不给 `UserRef` / `SceneRef` 增加通用 parent 字段。只有确实参与实体消歧的父坐标进入复合 `id`，纯拓扑
  与查询上下文仍留在 Uninfo Session 或运行时 Target。
- 不公开结构化 Namespace、复合 ID 值对象、Provider 或 Registry；当前平台的严格构造与解析保持私有。

## 带来的影响

- 有利：namespace 规则更稳定，Telegram Topic 与 QQ 场景局部用户使用同一种字段边界。
- 代价：某些 `RefContext` 方法返回的完整 `id` 不再等于调用方传入的局部 ID，平台必须维护复合 ID
  parser。
- 风险：复合格式一旦发布就是持久化契约；构造、Target 解析、codec golden 与不同 parent 的相等性测试必须
  同时固定其规范形式。

## 落实与确认

- 实现位置：`src/nonebot_plugin_uniref/_platforms/telegram.py`、`qqapi.py` 与 `context.py`。
- 自动化验证：Telegram 正负 Chat Topic、QQ 群/Guild 隔离、频道私信 Target、复合 ID 严格解析、codec
  golden 与直接 parent Scene。

## 替代关系

- 被替代：[ADR-0012：将局部 ID 的有效范围放入 namespace](0012-put-local-id-scope-in-namespace.md)。
- 部分替代 [ADR-0005](0005-use-minimal-per-entity-identity-namespaces.md) 把局部场景 authority 放入
  namespace 的字段放置规则；User/Scene 分别解析、App authority、fail-closed 与最小值对象原则保持不变。
- 采用 [ADR-0002](0002-generate-persistent-identity-from-uninfo-facts.md) 中“parent-local ID 生成完整
  opaque ID”的方向，并由本决定固定 namespace 与 ID 的统一边界。

## 相关文档

- [ADR-0011：以单一 RefContext 注入事件引用上下文](0011-use-a-single-ref-context-dependency.md)
- [项目边界与公开契约](../architecture/overview.md)
- [平台支持矩阵](../architecture/platform-support.md)
- [Uninfo scene_path 与可持久化场景身份](../architecture/scene-path-and-durable-identity.md)
