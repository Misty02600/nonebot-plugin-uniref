# ADR-0011：以单一 RefContext 注入事件引用上下文

## 状态

已采纳

## 日期

2026-08-31

## 当时遇到了什么

事件处理函数既可能需要当前 User/Scene Ref，也可能需要 operator、At 目标等同 family ID，或当前 Scene 的
直接 parent。分别增加 `EventUserRef`、`EventSceneRef`、`EventParentSceneRef` 会让依赖入口按实体角色增长；
把无参数 parent 查询塞进只负责 `user(id)` / `scene(id)` 的构造器，又会混淆 RefContext 的职责。

另一个关键边界是失败时机。独立 DI 参数可以在 Handler 执行前把 `RefUnavailableError` 转成 skip；上下文
属性只能在 Handler 实际访问时求值，不能在可能已经发生副作用后伪装成依赖解析阶段的 skip。

## 最后决定

1. 事件处理函数只公开注入 `RefContext`，移除 `EventUserRef` 与 `EventSceneRef`，不新增
   `EventParentSceneRef`。
2. RefContext 通过非可空的 `user_ref`、`scene_ref` 和可空的 `parent_scene_ref` 属性提供当前 Session
   实体。`parent_scene_ref` 没有直接 parent 时返回 `None`，但不隐式返回当前 Scene。
3. 同 family 的显式局部 ID 使用 `build_user_ref(id)` 与 `build_scene_ref(id)`。它们只构造和校验持久化值，
   不查询实体资料、存在性、权限或可达性。
4. `get_user_ref()`、`get_scene_ref()` 与 `get_parent_scene_ref()` 保留为非 DI 的显式 Session 入口，并复用
   同一 RefContext 实现。
5. 只有 RefContext 本身因缺少 Session、来源未验证或上下文事实不足而无法建立时，DI 才跳过 Handler。
   上下文成功注入后，已存在实体的 `RefUnavailableError` 保持可见；Bot、Session、Event 矛盾继续报错。

## 为什么这样选

- 一个 Handler 只注入一个身份上下文，当前实体、parent 和任意已知 ID 使用同一套来源验证与平台规则。
- 属性与 `build_*_ref()` 的名称区分“当前已有值”和“根据显式局部 ID 构造值”，也避免被误解为 Uninfo
  Interface 或平台 API 查询。
- Uninfo 的当前 User 与 Scene 是 Session 的必填实体，直接 parent 则是正常可选关系；只让 parent 缺失返回
  `None`，不会把所有属性污染成可空类型。
- `parent_scene_ref` 不自行退回当前 Scene，调用方仍可用 `refs.parent_scene_ref or refs.scene_ref` 明确选择
  parent-first 业务颗粒度。
- 不在属性访问时隐藏控制流；Handler 已开始运行后出现的身份失败不会被伪装成前置依赖不适用。

## 没有采用的方案

- 不继续按当前用户、当前场景、parent、operator 或 mention 增加依赖注入类型。
- 不在注入 RefContext 时预先生成所有 Ref；这会让只需要 Scene 的 Handler 被不可用 UserRef 过度阻断。
- 不让 `user_ref` / `scene_ref` 返回 `None`，也不让 `parent_scene_ref` 隐式实现 parent-or-self。
- 不增加 `try_parent_scene_ref()`、`require_parent_scene_ref()` 或 parent 专用异常。
- 不在属性内部抛出 `SkippedException`；属性可能在 Handler 已经执行部分副作用后才被访问。

## 带来的影响

- Handler 的常规入口收敛为 `refs: RefContext`；当前 Ref 需要在函数体中通过属性取得。
- 原来依赖单项 Event Ref 的 Handler 不再拥有参数解析阶段的单项自动 skip；访问失败表现为明确异常。
- parent-first 业务可以用 `refs.parent_scene_ref or refs.scene_ref`，无需为正常缺失捕获异常。
- 非 DI 调用、持久化 Ref、codec、namespace/id 边界和 Target 转换不受影响。

## 落实与确认

- 实现位置：`src/nonebot_plugin_uniref/_platforms/context.py`、`params.py` 与包顶层导出。
- 自动化验证：单一 DI 声明、缺少 Session/未验证来源 skip、属性与构造方法、可选 parent、已有但无效的
  parent、公开导出及平台 identity 用例。

## 替代关系

- 部分替代 [ADR-0001](0001-adopt-minimal-entity-ref-protocol.md) 中公开 `EventUserRef` / `EventSceneRef`
  的依赖注入方案；最小 Ref 值对象和直接函数原则保持不变。
- 部分替代 [ADR-0007](0007-bind-id-construction-to-ref-context.md) 中保留独立 Event Ref 别名及
  `user(id)` / `scene(id)` 命名的决定；绑定上下文、按 family 构造和不增加业务角色入口的原则保持不变。

## 相关文档

- [项目边界与公开契约](../architecture/overview.md)
- [平台支持矩阵](../architecture/platform-support.md)
- [ADR-0010：以稳定 namespace 配合完整规范 ID](0010-use-stable-namespaces-and-complete-entity-ids.md)
