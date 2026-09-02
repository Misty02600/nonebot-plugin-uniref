# PLAN-0002：从事件上下文生成父场景 Ref

| 状态 | 优先级 | 完成日期 |
| --- | --- | --- |
| 已完成 | 中 | 2026-09-02 |

## 完成结果

`RefContext` 新增可空的 `parent_scene_ref` 属性，用于取得当前 Uninfo Scene 的直接 parent Ref。当前 User、
Scene 也统一由同一个上下文的 `user_ref` / `scene_ref` 提供；没有引入平台专用 DI 类型、通用 Scene 重载或
“业务容器”抽象。

同时统一了持久化字段边界：namespace 表示产品空间、签发 authority 与 ID family；`id` 保存完整实体
ID。这个边界使直接 parent 能沿用当前场景已验证的 namespace，而无需为 Telegram Topic 单独改写。

## 最终行为

| 输入 | 结果 |
| --- | --- |
| 当前 Scene 有直接 parent | 使用当前已验证 Scene namespace、parent 自己的 Uninfo type 与 ID 构造 `SceneRef` |
| 当前 Scene 没有 parent | 返回 `None` |
| parent 已存在但无法形成稳定 Ref | 保留相应异常，不当作 parent 缺失 |
| Uninfo 把 parent 标成 `GUILD` | 保留为 `SceneKind.GUILD`，UniRef 不推测或纠正上游语义 |
| 需要祖先或业务容器 | 不递归；由调用方逐层取得上下文或直接构造已知完整 Ref |

`scene_ref`、`get_scene_ref()` 与 `build_scene_ref(id)` 仍表示当前场景 family，不会自动提升到 parent。
`parent_scene_ref` 不隐式回退；业务需要 parent-or-self 时使用
`refs.parent_scene_ref or refs.scene_ref`。

为保持字段语义一致，本次固定三种复合 ID：

- Telegram Topic：`namespace=Telegram`，`id=<chat_id>:<message_thread_id>`；
- QQ 群成员：`namespace=QQAPI:<AppID>:group`，`id=<group_openid>:<member_openid>`；
- QQ 频道用户：`namespace=QQAPI:<AppID>:guild`，`id=<guild_id>:<user_id>`。

没有加入旧格式 decoder 或迁移入口。

## 实现位置

- `src/nonebot_plugin_uniref/_platforms/context.py`：当前 Ref 属性、完整 identity 构造与 `parent_scene_ref`。
- `src/nonebot_plugin_uniref/_platforms/telegram.py`：Topic 复合 ID 构造、解析与 Target 恢复。
- `src/nonebot_plugin_uniref/_platforms/qqapi.py`：群成员及频道用户复合 ID 构造、解析与 Target 恢复。
- `src/nonebot_plugin_uniref/_platforms/_validation.py`：数字 ID family 与 Telegram Topic 复合 ID 的格式校验。
- README、架构文档与 ADR-0010：同步字段边界和公开行为。

## 验证

- Discord Channel → Guild、QQAPI Channel → Guild、Telegram Topic → 直接 parent 均有平台测试。
- 缺少 parent 返回 `None`、已有但不可表达的 parent 保留异常、不同 Telegram Chat 下相同 thread、不同 QQ
  群/Guild 下相同局部用户 ID、复合 ID Target 恢复与 codec golden 均有测试。
- 完整测试：`192 passed`。
- Ruff 检查与格式检查：通过。
- basedpyright：`0 errors, 0 warnings, 0 notes`。
- `git diff --check`：通过。

## 相关文档

- [ADR-0002：由 Uninfo 事实生成持久化身份](../../adr/0002-generate-persistent-identity-from-uninfo-facts.md)
- [ADR-0007：用 RefContext 承载上下文限定的 ID 构造](../../adr/0007-bind-id-construction-to-ref-context.md)
- [ADR-0010：以稳定 namespace 配合完整规范 ID](../../adr/0010-use-stable-namespaces-and-complete-entity-ids.md)
- [ADR-0011：以单一 RefContext 注入事件引用上下文](../../adr/0011-use-a-single-ref-context-dependency.md)
- [平台支持矩阵](../../architecture/platform-support.md)
