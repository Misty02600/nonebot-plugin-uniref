# v0.1 平台提取与目标转换支持

## 这张表约束什么

本页只约束 `get_user_ref` 和 `get_scene_ref` 从 Uninfo Session 自动提取 Ref 的范围。调用者仍可直接构造
`UserRef` / `SceneRef`，codec 也不会维护平台白名单。

NoneBot 插件元信息中的 `supported_adapters` 当前填写 `~onebot.v11`、`~telegram` 和 `~discord`。它描述
UniRef 已验证自动提取与集成的 Adapter，不是 Ref 的平台 scope 白名单；直接构造与 codec 仍然与 Adapter
无关。

自动提取以 `(session.adapter, session.scope)` 为支持单位。相同 scope 经过不同 Adapter 出现时，只有在字段
来源和 ID 兼容性都经过核对后才加入；仅仅名称相同不足以证明可以生成相同的持久化 Ref。

核对基线是已安装的 `nonebot-plugin-uninfo 0.11.1`。本地 Uninfo 工作树的相关身份提取形状与安装版一致，
但本地未提交修改不作为 UniRef 的依赖契约。

## 当前支持

| Uninfo Adapter | scope | `UserRef.id` | `SceneRef.id` | 当前边界 |
|---|---|---|---|---|
| `OneBot V11` | `QQClient` | OneBot `user_id`，即 QQ 号 | 私聊使用对方 QQ 号；群聊使用群号 | 直接使用原始 ID；不同 Bot 不加入 Ref |
| `Telegram` | `Telegram` | Telegram User ID | 私聊、群聊使用 User/Chat ID | topic 的 thread ID 只在 chat 内唯一，当前拒绝 |
| `Discord` | `Discord` | Discord User Snowflake | Guild、Channel 使用各自 Snowflake；Uninfo 私聊使用 User ID | Snowflake 可直接使用；parent 只作为拓扑 |

这些组合允许枚举值或完全相同的字符串值。其他组合统一抛出 `ValueError`，包括同一个 `Discord` 或
`QQClient` scope 经 Satori、OneBot V12、Mirai、Kritor、Milky 等 Adapter 提供的情况。

## Alconna Target 转换

`to_target()` 只为当前已验证来源生成 Target，并在传入 Bot 时要求 Adapter 与下表一致：

| Ref scope | Ref 类型或 Scene type | Target 语义 | 当前边界 |
|---|---|---|---|
| `QQClient` | User、private Scene | OneBot V11 私聊 | ID 直接作为 user_id |
| `QQClient` | group Scene | OneBot V11 群聊 | ID 直接作为 group_id |
| `Telegram` | User、private Scene | Telegram 私聊 Chat | ID 直接作为 chat_id |
| `Telegram` | group Scene | Telegram 群组 Chat | topic 尚未支持 |
| `Discord` | User、private Scene | Discord 私聊用户 | 真正发送时由 Alconna/Adapter 创建 DM channel；建议显式传 Bot |
| `Discord` | channel_text Scene | Discord 文字频道 | Channel Snowflake 全局唯一，不需要 parent 即可发送 |

以下形状明确拒绝：Discord Guild、Category、Voice，QQClient/Telegram 的 channel Scene，以及所有尚未验证
scope。这里的拒绝只说明当前 Alconna 集成不能从 Ref 构造受支持目标，不影响 Ref 本身的合法性与 codec。

## 为什么先限制来源

输出 Ref 不保存 Adapter。只要 UniRef 接受某个新来源，就等于承诺该来源与相同 scope 下现有 Ref 使用兼容
ID。默认拒绝可以让支持范围按证据增量扩大，而不会先生成之后难以迁移的持久化键。

新增来源时至少核对：

1. Uninfo 实际填入 `user.id`、`scene.id`、`scene.type` 和 parent 的字段；
2. 平台文档声明的 User、Scene ID 唯一范围；
3. 多 Bot 是否观察到同一裸 ID，以及不同实例是否可能出现相同裸 ID；
4. 与已支持 Adapter 是否产生相同语义和规范字符串；
5. 正常场景、局部 ID 场景和拒绝路径的自动化测试。

## 暂缓

| 来源 | 暂缓原因 |
|---|---|
| QQAPI | User ID 是否 App/Bot 局部以及稳定 authority 的取值尚未确定 |
| Satori | 仍需分别核对各 platform 与原生 Adapter 的 ID 兼容性 |
| OneBot V12 | `platform` 可以改变 ID 语义，不能把协议名本身当作身份范围 |
| Mirai、Kritor、Milky 等 QQClient 来源 | 很可能兼容 QQ 号和群号，但尚未逐个核对 Uninfo 提取与边界事件 |
| 其他 Uninfo Adapter/scope | 尚未进入 v0.1 首批审计 |

## 依据

- [OneBot 11 公开 API](https://github.com/botuniverse/onebot-11/blob/master/api/public.md)把 `user_id` 定义为
  QQ 号、`group_id` 定义为群号。
- [Telegram Bot API](https://core.telegram.org/bots/api)把 User ID 与 Chat ID 定义为各自实体的唯一标识；
  [TDLib messageThreadInfo](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1message_thread_info.html)
  明确 thread ID 只在 chat 内唯一。
- [Discord API Reference](https://docs.discord.com/developers/reference)说明 Snowflake ID 在 Discord 范围内
  唯一；Uninfo 0.11.1 使用 User、Guild 和 Channel 的这些 ID。
