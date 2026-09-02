# ADR-0012：将局部 ID 的有效范围放入 namespace

## 状态

已采纳

## 日期

2026-09-02

## 当时遇到了什么

ADR-0010 为保持 namespace 静态，把 Telegram Topic 的 Chat ID、QQ 群成员的群 ID 和 QQ 频道用户的 Guild ID
与当前实体 ID 拼成 `Ref.id`。虽然组合后的 Ref 能够唯一定位实体，但 `id` 不再等于 Uninfo 和平台提供的当前
实体 ID；调用方还必须了解各平台私有的拼接 grammar，`build_*_ref(id)` 也可能返回不同的 `Ref.id`。

这些父级坐标的真实作用是限定局部 ID 在哪里有效，而不是构成当前实体本身的 ID。

## 最后决定

1. `Ref.id` 只保存被引用实体自身的单个规范 ID。UniRef 不把 parent 或其他实体坐标拼入 `id`。
2. `namespace` 表达 ID 的产品空间、签发 authority、ID family，以及使局部 ID 唯一所必需的具体作用域。
   仅表示拓扑、查询或发送上下文的 parent 仍不进入 Ref。
3. 当前局部 ID 采用以下表示：
   - Telegram Topic：`namespace=Telegram:<chat_id>`，`id=<message_thread_id>`；
   - QQ 群成员：`namespace=QQAPI:<AppID>:group:<group_openid>`，`id=<member_openid>`；
   - QQ 频道用户：`namespace=QQAPI:<AppID>:guild:<guild_id>`，`id=<user_id>`。
4. `RefContext.build_user_ref(id)` 与 `.build_scene_ref(id)` 只利用当前上下文选择 namespace；通过校验的输入
   保持为返回值的 `Ref.id`。内部 identity policy 不再具有改写 ID 的能力。
5. namespace 继续是一个不透明字符串；平台 parser 保持私有，外层 codec 把完整 namespace 作为一个字段
   做规范百分号编码。

## 为什么这样选

- `id` 始终能按同一种方式理解，也与 Uninfo 的 `User.id` / `Scene.id` 保持一致。
- namespace 直接回答“这个 ID 在哪里可以比较”；同一个局部 ID 出现在不同群、Chat 或 Guild 时自然不相等。
- 调用方从 At、operator 或配置取得平台 ID 后，无需理解或构造复合 ID。
- 对于可发送的 Ref，Target 仍能从 namespace 恢复发送所需的 Chat 或 Guild 坐标，不需要增加公开 parent
  字段；QQ 群成员 UserRef 仍不构成发送地址。

## 没有采用的方案

- 不继续使用 ADR-0010 的静态 namespace 与复合 `Ref.id`；它保证唯一性，但混淆了实体 ID 与其有效范围。
- 不增加结构化 Namespace、复合 ID 值对象或通用 parent 字段；现有三个 Ref 字段已经足以表达相等性。

## 带来的影响

- 有利：`build_*_ref(id).id == id` 成为结构约束，README 和业务代码不再需要解释平台私有 ID 拼接格式。
- 代价：局部 ID 的 namespace 会随 Chat、群或 Guild 改变；子场景与 parent 不一定共享 namespace，平台
  resolver 必须分别构造它们。
- 兼容：这会改变 v0.4.0 已生成的三类持久化值。项目不增加旧格式分支或迁移 API；已有数据需要由业务在
  升级前按自己的存储边界处理，旧值不会与新提取的 Ref 相等。

## 落实与确认

- 实现位置：`src/nonebot_plugin_uniref/_platforms/context.py`、`telegram.py`、`qqapi.py` 与 `_types.py`。
- 自动化验证：Telegram Topic 提取、parent 与 Target；QQ 群/Guild 隔离与频道私信 Target；namespace
  parser 边界、`build_*_ref()` ID 保持及 codec golden。

## 替代关系

- 替代：[ADR-0010：以稳定 namespace 配合完整规范 ID](0010-use-stable-namespaces-and-complete-entity-ids.md)。
- 延续：[ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)。

## 相关文档

- [项目边界与公开契约](../architecture/overview.md)
- [平台支持矩阵](../architecture/platform-support.md)
- [Uninfo scene_path 与可持久化场景身份](../architecture/scene-path-and-durable-identity.md)
