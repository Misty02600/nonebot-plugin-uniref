# 后续验证问题

## 已经落实的 v0.1 细节

[ADR-0001](../adr/0001-adopt-minimal-entity-ref-protocol.md) 已实现并由自动化测试保护：

- `UserRef` / `SceneRef` 会拒绝非字符串和空组件；
- codec 使用 `uniref:v1:<kind>:...` 与规范 UTF-8 百分号编码；
- 畸形输入、未知 kind、不支持版本和非规范编码使用 `ValueError`，错误参数类型使用 `TypeError`；
- SceneType 映射为 `private`、`group`、`guild`、`channel_text`、`channel_category`、`channel_voice`；
- `EventUserRef` / `EventSceneRef` 使用缓存开启的普通 `Depends`；
- 自动提取只接受 OneBot V11 × QQClient、原生 Telegram 和原生 Discord 三个已验证来源组合；其他
  Adapter/scope 组合默认拒绝。
- 可选 Alconna 集成支持从上述来源中的可发送 User/Scene Ref 构造 Target；可选 Bot 用于验证 Adapter 并
  绑定执行者，不支持的场景明确失败。

## 发布前仍值得补充的证据

### 1. 真实 Adapter fixture

当前 scope 与多 Bot 测试使用最小会话 fixture，已经证明内部相等性规则，但还没有录制真实 Adapter 事件。
发布前可至少补充：

- OneBot V11 × QQClient 下两个 Bot 观察同一用户；
- 原生 Telegram 的普通群聊与 topic；
- 原生 Discord 的 User、Guild、Channel 和 parent 变化；
- Satori Discord、OneBot V12 Discord 等未验证来源被拒绝的实际事件。

这些测试用于验证 Uninfo 实际填充的 `scope`、`platform`、`self_id` 和 SceneType 与当前假设一致；若上游输入
形状不同，应修正提取层或缩小支持范围，不能改变已经编码的 v1 Ref 含义。

### 2. Python 版本矩阵

本地验证使用 CPython 3.14.2。项目声明支持 Python 3.11 及以上，发布前仍需由 CI 覆盖 3.11、3.12、3.13
和 3.14，避免只凭静态检查推断运行时兼容。

## v0.1 之后再讨论

- SQLAlchemy、JSON、Redis 等储存集成；
- 业务 `OwnerKey` / partition 模型；
- `MemberRef`、Bot/Login 上下文；
- Ref 到当前资料的查询、需要 I/O 的异步 Route resolver 与可达性缓存；
- 跨平台账号绑定形成的 Person/AccountLink。

不实现这些扩展的实际影响是：业务插件仍需决定自己的表结构、业务维度和查询或发送策略；它们不需要再为
User/Scene Ref 发明各自的序列化协议。
