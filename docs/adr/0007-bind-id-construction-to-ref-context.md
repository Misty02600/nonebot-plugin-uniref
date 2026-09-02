# ADR-0007：用 RefContext 承载上下文限定的 ID 构造

## 状态

已采纳

## 日期

2026-08-29

## 当时遇到了什么

`get_user_ref()` 与 `get_scene_ref()` 只能取得当前 Session 的默认用户和场景；业务还会引用 operator、At
目标或配置中的已知 ID。为每种角色增加专用函数会让 API 随业务需求增长，而让调用方反复传入 Bot、
Session、Event 和 SceneType 又会暴露 UniRef 的内部验证参数。

## 最后决定

1. `get_user_ref()` / `get_scene_ref()` 和 `EventUserRef` / `EventSceneRef` 继续表示当前
   `session.user` 与 `session.scene`。
2. 公开依赖 `RefContext`；业务取得属于当前 ID family 的规范 ID 后，只调用：

   ```python
   user = refs.user(user_id)
   scene = refs.scene(scene_id)
   ```

3. RefContext 内部绑定当前 Bot、Uninfo Session 和必要 Event。`user(id)` 沿用当前 User namespace；
   `scene(id)` 同时沿用当前 Scene namespace 与 type。
4. 调用方负责从 operator、At 或其他对象中提取并确认规范 ID；UniRef 不猜字段、不查询资料，也不证明目标
   当前存在、可达或拥有权限。
5. 与当前上下文无关的完整身份直接构造 `UserRef` / `SceneRef`。不增加角色 enum、专用 mention 包装、
   Provider、Registry 或 Uninfo `Interface` 依赖。

## 为什么这样选

- 业务 API 只表达“使用哪个 ID”，平台所需的 authority 与 Event 校验留在内部。
- 当前默认实体与其他已知 ID 复用一套 namespace 规则，不为每个业务角色发明入口。
- Scene type 来自已验证上下文，避免便利 API 借当前事件切换身份 family 或场景种类。

## 带来的影响

- At、operator 和配置 ID 都能使用同一个入口，但调用方必须遵守对应 Adapter 的 ID 契约。
- 平台以后改变内部事实来源时，可以只改 RefContext 构造，不改变业务处理器签名。
- 便利 API 不支持跨上下文猜测；已知完整 namespace/type/id 时使用底层值对象。

## 落实与确认

- 实现位置：`src/nonebot_plugin_uniref/_platforms/context.py`、`params.py` 与包顶层导出。
- 自动化验证：当前实体注入、已知 ID 构造、QQAPI family 约束和公开导出。

## 相关决定

- [ADR-0011](0011-use-a-single-ref-context-dependency.md)部分替代了独立 Event Ref 别名和
  `user(id)` / `scene(id)` 命名；RefContext 绑定来源与按 family 构造的原则保持有效。
- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)
- [ADR-0008：自动提取只承诺每个 Adapter 单 Bot](0008-limit-automatic-extraction-to-one-bot-per-adapter.md)
- [ADR-0010：以稳定 namespace 配合完整规范 ID](0010-use-stable-namespaces-and-complete-entity-ids.md)
