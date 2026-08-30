# ADR-0004：通过可选 Alconna 集成从 Ref 派生发送目标

## 状态

已采纳

## 日期

2026-08-17

## 当时遇到了什么

ADR-0001 为保持首版边界最小，暂不提供 Ref 到 Alconna `Target` 的转换。随后的原型使用确认了一个直接用例：
业务插件把确定的用户或场景 Ref 保存后，需要能够重新构造稳定的主动发送地址，而不应再次实现 scope、
SceneType 和 Target 标志之间的映射。

Identity 与 Route 仍不完全等价。一个实体可以身份明确但不可发送，例如 Discord Guild；一个可发送目标也可能
因 Bot 离线、权限变化或平台限制而暂时不可达。Bot 还是运行时执行者，不应为了发送能力默认进入 Ref 相等性。

## 最后决定

增加可选的 Alconna 集成：

```python
def to_target(
    ref: UserRef | SceneRef,
    *,
    bot: Bot | None = None,
) -> Target: ...
```

`to_target()` 是只读取 Ref 和可选 Bot 的同步、确定性转换，不访问平台、数据库或可达性缓存。省略 Bot 时，
Target 依靠 scope 与 Adapter 选择运行时 Bot；显式传入 Bot 时验证 Adapter 并保存 `self_id` 与可用 platform。

转换只接受已经验证的 scope 与可发送 Scene 类型。合法 Ref 若无法形成当前支持的目标，抛出
`TargetUnavailableError`；缺少可选依赖时给出安装 `nonebot-plugin-uniref[alconna]` 的错误提示。

首批规则与当前身份来源对齐：OneBot V11 × QQClient、原生 Telegram、原生 Discord。UserRef 映射为私聊
目标；QQClient 与 Telegram 支持 private/group Scene，Discord 支持 private/channel_text Scene。Guild、
Category、Voice、Telegram topic 及未验证 scope 不静默生成目标。

## 为什么这样选

- Ref 仍是唯一持久化数据；Target 在使用时派生，不把瞬时 Bot 或 Adapter 写入身份相等性。
- 单一入口消除业务插件重复映射，同时允许以后在内部按平台扩展规则。
- 可选 Bot 既支持稳定地址复用，也允许响应器外主动发送明确选择执行者。
- 明确失败保留“身份确定但不可发送”的事实，避免返回看似有效却没有受支持语义的 Target。

## 没有采用的方案

- 不直接持久化 Alconna Target；它包含运行时路由信息，且不替代 UniRef 的规范 codec。
- 不引入 `BotRef`、`RouteRef`、Registry 或可达性缓存。
- 不让转换隐式查询平台；未来确有需要时另行增加异步 resolver，而不改变同步转换的含义。
- 不为所有 `SupportScope` 猜测 Target 规则，也不承诺所有 Scene 都是可发送目标。

## 带来的影响

- 有利：业务插件可以执行 `decode_ref()` → `to_target()`，稳定恢复主动发送地址。
- 有利：核心 Ref/codec 不强制安装 Alconna；导入 UniRef 时也不会加载可选依赖。
- 代价：调用方仍需处理 `TargetUnavailableError`，并在需要确定执行者时提供 Bot。
- 风险：Alconna 的目标语义与平台能力会演进，因此每个新增 scope 和 Scene 类型都需要独立验证。

## 落实与确认

- 实施情况：已落实。
- 代码：`src/nonebot_plugin_uniref/alconna.py`；当前由顶层包直接导出，依赖策略见 ADR-0009。
- 首版发布前为避免与 Uninfo 的 `to_target()` 混淆，公开入口更名为 `ref_to_target()`；Ref→Target 语义不变。
- 首版发布前的路由审计将显式 Bot 收敛为严格 selector：同一账号重连可继续执行，其他账号不再作为回退；
  Target 仍不保存 Bot 对象或在线状态。
- 自动化验证：`tests/test_target.py` 覆盖三种 scope、可发送 Scene、codec 后重建、显式 Bot 绑定、
  Adapter 不匹配和所有当前拒绝路径。

## 替代关系

- 部分替代：[ADR-0001：v0.1 采用最小实体 Ref 协议](0001-adopt-minimal-entity-ref-protocol.md)中“不提供 Ref
  到 Alconna Target 转换”的非目标。
- 被部分替代：[ADR-0009：将 Alconna 设为核心依赖](0009-make-alconna-a-core-dependency.md)替代了可选依赖、
  延迟导入和缺少依赖时运行期失败的决定；本 ADR 的 Ref→Target 派生语义继续有效。

## 相关文档

- [ADR-0005：以 namespace 表达按实体解析的最小相等域](0005-use-minimal-per-entity-identity-namespaces.md)增加了能从
  identity domain 恢复必要 AppID 的 Target 规则。
- [项目边界与公开契约](../architecture/overview.md)
- [平台提取与目标转换支持矩阵](../architecture/platform-support.md)
