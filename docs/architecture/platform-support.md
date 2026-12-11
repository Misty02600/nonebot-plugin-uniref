# 平台提取与目标转换支持

## 这张表约束什么

本页约束 `RefContext` 能从当前 Bot、Uninfo Session 与可选 Event 证明哪些 identity namespace/family，也约束
复用同一规则的 `get_user_ref` / `get_scene_ref` / `get_parent_scene_ref`。调用者仍可直接构造
`UserRef` / `SceneRef`，codec 也不会维护平台白名单。

NoneBot 插件元信息中的 `supported_adapters` 当前填写 `~onebot.v11`、`~milky`、`~telegram`、`~discord`、
`~qq` 和 `~feishu`。
它描述 UniRef 至少有一类已验证自动提取与集成的事件，不表示该 Adapter 的所有事件都能生成两种 Ref；
直接构造与 codec 仍然与 Adapter 无关。

自动提取先以 `(session.adapter, session.scope)` 选择来源规则，再分别判断 User 与 Scene。相同 scope 经过
不同 Adapter 出现时，只有在字段来源和 ID 兼容性都经过核对后才加入；同一 Session 的一种 Ref 可成功而
另一种失败。

`RefContext` 不扩大这张表的已验证来源。内部 `bot + session + event` 只证明调用方 ID 应使用哪个
namespace/family；库会校验已知 family 的本地 ID grammar，调用方仍负责保证 ID 确实来自该 family。
`get_user_ref()` 固定使用
`session.user.id`，不表示 operator 或任意事件角色；`get_scene_ref()` 固定使用当前 Scene。平台 resolver
可以把 Session 已提供的 parent-local 坐标纳入 namespace，但不从 raw Event 修正 Session 的实体事实。

`RefContext.user_ref` / `.scene_ref` 提供当前 Session 实体；`build_user_ref(id)` 只能在当前已开放的用户
family 中替换局部 ID，`build_scene_ref(id)` 只能在当前 Scene family/type 中替换局部 ID。平台规则从
绑定上下文选择 namespace，传入的规范 ID 保持为 `Ref.id`。`parent_scene_ref` 使用直接 parent 的 Uninfo type/id，不解释或
纠正上游实体种类；没有 parent 时返回 `None`，parent 已存在但无法形成稳定 Ref 时仍抛出异常。不能借
一个群、C2C 或频道上下文构造另一
family/type 的 Ref。

核对基线是已安装的 `nonebot-plugin-uninfo 0.11.1`；Telegram Topic 还核对了
`nonebot-adapter-telegram 0.1.0b20` 与 `nonebot-plugin-alconna 0.62.1`。本地 Uninfo 工作树的相关身份提取
形状与安装版一致，但本地未提交修改不作为 UniRef 的依赖契约。

自动提取的支持矩阵以“一个 NoneBot 进程内，每个 Adapter 最多一个 Bot”为部署前提。同 Adapter 多 Bot
产生相同 Session cache key 时不做恢复；Bot 与 Session 的 `self_id` 不一致会统一拒绝。这个运行时边界不
影响持久化相等域，App-local ID 仍需用 AppID 隔离。

UniRef 的 wheel 元数据不直接声明具体 Adapter；平台事件类只在对应提取路径按需导入。六个已支持 Adapter
均以审计版本线加入测试依赖，并使用真实 Event → Uninfo Session fixture；实际 Bot 项目仍按所用 Adapter
自行安装。

## 当前支持

| Uninfo 来源与事件形状 | UserRef | SceneRef | 持久化 namespace | 当前边界 |
|---|---|---|---|---|
| `OneBot V11` / `Milky` × `QQClient` | QQ 号 | 私聊使用对方 QQ 号；群聊使用群号 | `QQClient` | 两种来源生成相同 Ref；Adapter 与 Bot 不加入身份 |
| `Telegram` × `Telegram` | Telegram User ID | 私聊、群聊使用 User/Chat ID；channel_text 使用 Thread ID（`parent_scene_ref` 为 `guild` + Chat ID） | User、私聊、群聊及 Topic 父场景使用 `Telegram`；Topic 使用 `Telegram:<Chat ID>` | Uninfo 0.11.1 的 Forum Topic 消息与编辑事件提供完整 parent + thread；UniRef 不从 raw Event 修正其他 Session 形状 |
| `Discord` × `Discord` | Discord User Snowflake | Guild、Channel 使用各自 Snowflake；Uninfo 私聊使用 User ID | `Discord` | Snowflake 可直接使用；parent 只作为拓扑 |
| `QQ` × `QQAPI` C2C | `user_openid` | private Scene 使用同一个 `user_openid` | User 使用 `QQAPI:<QQ AppID>:c2c`；Scene 使用 `QQAPI:<QQ AppID>` | 要求无 parent 且 `scene.id == user.id`；AppID 参与相等性 |
| `QQ` × `QQAPI` 群聊 | `member_openid` | group Scene 使用 `group_openid` | User 使用 `QQAPI:<QQ AppID>:group:<group_openid>`；Scene 使用 `QQAPI:<QQ AppID>` | UserRef 按 App 与群隔离且不可转为 Target；Scene 按 App 隔离 |
| `QQ` × `QQAPI` 公开文字子频道 | `author.id / resolved.user_id` | channel_text Scene 使用 `channel_id`（`parent_scene_ref` 为 `guild` + `guild_id`） | User 使用 `QQAPI:<QQ AppID>:guild:<guild_id>`；Scene（含 `parent_scene_ref`）使用 `QQAPI:<QQ AppID>` | 只接受普通/At 消息与 `chat_type=0, scene=guild` 按钮；相同 Guild 的不同子频道共享 UserRef |
| `Feishu` × `Feishu` 飞书国内版消息 | `sender_id.open_id` | 私聊使用同一个 `open_id`；群聊使用 `chat_id` | User/private Scene 使用 `Feishu:<Feishu AppID>`；group Scene 使用 `Feishu` | 只接受 `is_lark=False` 且未设置自定义 `api_base` 的普通私聊/群聊消息 |
| `Feishu` × `Feishu` Lark 海外版消息 | `sender_id.open_id` | 私聊使用同一个 `open_id`；群聊使用 `chat_id` | User/private Scene 使用 `Lark:<Lark AppID>`；group Scene 使用 `Lark` | 只接受 `is_lark=True` 且未设置自定义 `api_base` 的普通私聊/群聊消息；与国内版 `Feishu` 命名空间隔离 |

### QQ 官方身份与持久化边界

腾讯的唯一身份机制明确说明：不同 Bot AppID 得到的用户 OpenID、群 OpenID 和频道侧 OpenID 不同；同一
Bot 在不同群里看到同一用户的 `member_openid` 也不同。因此 QQ 的稳定地址至少要保留 Bot authority、目标
种类/ID family 与原始 ID，不能只保存裸 OpenID。

官方没有规定一个通用数据库字符串或要求使用 UniRef 这样的 codec。腾讯维护的实现采用的是同一组结构化
坐标：新 Node SDK 的 `ReplyTarget` 分开保存 `scope` 与 `targetId`；OpenClaw QQ Bot 在多账户发送时又把
`accountId` 与 `qqbot:c2c|group|channel:<ID>` 目标分开。由此可以推断，UniRef 的
`namespace + Ref kind/Scene type + id` 是把官方坐标规范化为可比较持久值，而不是 QQ 官方线格式。

持久化用户相关 Ref 还受 QQ 机器人运营规范约束：采集或存储用户数据前需要取得同意并披露用途和范围，
用户要求或终止使用机器人时应按规范删除相关数据。UniRef 只负责身份值，不替业务完成同意、保留期限或
删除流程。

QQAPI namespace 不携带数字版本。Scene 的场景种类已经在 `SceneRef.type` 中，所以已支持的 `private`、`group`、`channel_text` 场景，以及公开文字子频道经 `parent_scene_ref` 产出的 `guild` 父场景（`id=<guild_id>`），统一共用 `QQAPI:<QQ AppID>`；UserRef 没有对应类型字段，C2C、群成员与频道用户又是三套不可比较的 ID，因此其 namespace 保留 `c2c` / `group` / `guild`。群成员的 `member_openid` 只在具体群内有效，频道用户 ID 只在具体 Guild 内有效，所以对应 `group_openid` / `guild_id` 也进入 UserRef namespace；这两个局部作用域值为避免 namespace 分隔歧义而拒绝冒号。`Ref.id` 仍分别是 `member_openid` 与频道用户 ID。`UserRef.encode()` / `SceneRef.encode()` 把完整 namespace 和 id 各作为一个字段规范编码一次，调用者不应自行拆分或拼接内部组件。

建立 `RefContext` 时，凡属来源未验证或当前形状不受支持的情况均抛出 `RefUnavailableError`，并在依赖注入阶段转为 `SkippedException` 跳过当前 Handler（缺少 Uninfo `Session` 时同样由上游依赖跳过）：包括同一个 `Discord` 或 `QQClient` scope 经 Satori、OneBot V12、Mirai 等尚未验证 Adapter 接入（Kritor 已停止维护，明确不在支持范围内）、不支持的 QQAPI / 飞书 / Lark 事件（如 QQ Guild 根场景事件、频道私信、其他 QQ 频道事件与未开放的交互场景）、无原始 Event 的 QQ 频道 Session 或其他不支持的无 Event 场景形状（仅凭 Uninfo 外形无法区分公开文字频道、metadata 查询回退和频道私信），以及飞书 / Lark 缺少布尔 `is_lark` 或配置了自定义 `api_base`。相反，`Bot`、`Session` 与 `Event` 事实互相矛盾在构造阶段直接抛出 `ValueError`（DI 不跳过）；成功注入后的属性、`build_*_ref()` 方法（如本地 ID 格式错误，或含 `:` 的歧义 `group_openid`）以及直接调用 `get_*_ref()` 函数时的异常均照常抛出。

例如 C2C UserRef 的原始 namespace 是 `QQAPI:app-1:c2c`，编码后的 namespace 组件是
`QQAPI%3Aapp-1%3Ac2c`。codec 把 namespace 整体作为一个字段，不拆分平台内部片段。

## Alconna Target 转换

`ref_to_target()` 只为当前已验证来源生成 Target，并在传入 Bot 时要求 Adapter 与下表一致：

Ref 本身和 codec 只保证通用字符串结构；`RefContext`、`get_*_ref()` 与 `ref_to_target()` 对 `QQClient`、
`Telegram`、`Discord` 的规范数字格式使用同一套私有校验。QQAPI、飞书与 Lark 的 `Ref.id` 是 opaque value，只
检查通用非空约束；QQAPI namespace 的动态组件另外禁止 `:`，以保持内部 grammar 无歧义。上下文构造的
格式错误抛出 `ValueError`；`ref_to_target()` 中的格式错误和不可发送形状统一抛出
`TargetUnavailableError`（`SerializeFailed` 子类）。

| Ref namespace | Ref 类型或 Scene type | Target 语义 | 当前边界 |
|---|---|---|---|
| `QQClient` | User、private Scene | QQClient 私聊 | ID 直接作为 user_id；已验证 OneBot V11 与 Milky |
| `QQClient` | group Scene | QQClient 群聊 | ID 直接作为 group_id；已验证 OneBot V11 与 Milky |
| `Telegram` | User、private Scene | Telegram 私聊 Chat | ID 直接作为 chat_id |
| `Telegram` | group Scene | Telegram 群组 Chat | ID 直接作为 chat_id |
| `Telegram:<chat_id>` | channel_text Scene | Telegram 群聊或私聊 Topic | namespace 提供 Chat ID，Ref ID 提供 Thread ID；正数 Chat ID 标记私聊，不使用 parent_id |
| `Discord` | User、private Scene | Discord 私聊用户 | 真正发送时由 Alconna/Adapter 创建 DM channel；建议显式传 Bot |
| `Discord` | channel_text Scene | Discord 文字频道 | Channel Snowflake 全局唯一，不需要 parent 即可发送 |
| `QQAPI:<QQ AppID>:c2c` | User | QQ C2C 私聊 | Target selector 固定约束该 AppID；错误 AppID 的 Bot 会被拒绝 |
| `QQAPI:<QQ AppID>:group:<group_openid>` | User | 不支持 | namespace 表示群内作用域，但 Ref ID 不是可用于 C2C 的 `user_openid` |
| `QQAPI:<QQ AppID>:guild:<guild_id>` | User | QQ 频道私信 | Ref ID 作为接收用户，namespace 恢复 `parent_id=guild_id`；Target 使用 `channel=True, private=True` |
| `QQAPI:<QQ AppID>` | private Scene | QQ C2C 私聊 | ID 作为 `user_openid`，Target selector 固定约束该 AppID |
| `QQAPI:<QQ AppID>` | group Scene | QQ 群聊 | ID 作为 `group_openid`，Target selector 固定约束该 AppID |
| `QQAPI:<QQ AppID>` | channel_text Scene | QQ 公开文字子频道 | ID 作为 `channel_id`；Guild parent 不参与发送，Target selector 固定约束该 AppID |
| `Feishu:<Feishu AppID>` | User、private Scene | 飞书私聊 | ID 作为 `open_id`；selector 约束 `is_lark=False`、默认 `api_base` 与该 AppID |
| `Feishu` | group Scene | 飞书群聊 | ID 作为 `chat_id`；selector 约束 `is_lark=False` 与默认 `api_base`，不把 AppID 加入群身份 |
| `Lark:<Lark AppID>` | User、private Scene | Lark 私聊 | ID 作为 `open_id`；selector 约束 `is_lark=True`、默认 `api_base` 与该 AppID |
| `Lark` | group Scene | Lark 群聊 | ID 作为 `chat_id`；selector 约束 `is_lark=True` 与默认 `api_base`，不把 AppID 加入群身份 |

`ref_to_target()` 统一通过 `extra["scope"]` 填充 `Target.scope`，而不挂载 Alconna 0.62.1 内置的 `SCOPES` selector（真实 `nonebot.adapters.Bot.__getattr__` 对未定义属性返回 `functools.partial`，会触发 `SCOPES` 中 `hasattr(bot, "platform")` 的误判）；已验证 Adapter、AppID、产品区域与显式 `self_id` 全部由 `Target.adapter` 与 UniRef 自身的 `selector` 约束。

`QQClient` Ref 不记录产生它的 Adapter，因此 Target 不添加单一 `adapter`，而是由 UniRef 的已验证 Adapter selector 只接受 OneBot V11 和 Milky。当前只有一个匹配 Bot 时会自然选中它；若同时在线多个匹配 Bot，Alconna 会随机选择，调用方要固定发送账号时应显式传入 Bot。显式 Bot 使用 Adapter 与 `self_id` selector 严格约束后续选择；同账号重连可继续执行，其他账号不回退。Kritor 即使也被 Alconna 归入 `QQClient`，也不会被隐式或显式选中。

QQAPI Ref 即使没有显式传入 Bot，也会从 identity namespace 恢复 AppID，并把它放入只接受同一 AppID 候选 Bot 的 selector；QQAPI Target 刻意保持 `self_id=None`。原因是 Alconna 0.62.1 的 `self_id` 快路径只按全局文本 ID 取 Bot，命中时不会再检查 Adapter 或 selector；若某个非 QQ Bot 恰好使用同值 `self_id`，就会绕过 authority 验证。保持 `self_id=None` 后，候选必须同时满足 `Target.adapter="QQ"` 与同一 AppID。

飞书与 Lark Target 共用 `adapter="Feishu"`、`scope="Feishu"`，同样保持 `self_id=None`。`Feishu` / `Feishu:*` 路由的 selector 严格要求 `is_lark=False`，`Lark` / `Lark:*` 路由严格要求 `is_lark=True`，二者互不跨区路由，且均拒绝配置自定义 `api_base` 的 Bot。User/private Scene 路由固定选择同一 AppID 的同区域 Bot；group Scene 省略 Bot 时可选择兼容的同区域 Bot，显式传入 Bot 时只允许同一 AppID 的同区域重连实例。Bot 是否已加入目标群、当前权限与可达性仍由平台发送 API 在运行时决定。Target 的 dump/load、equality 与 hash 不保存或比较 selector，因此 App-local 地址仍应持久化和比较 Ref，不能用派生 Target 代替。

Telegram Topic Target 从 namespace 与 Ref ID 恢复 `Target.id=chat_id` 与 `Target.extra["message_thread_id"]=thread_id`。显式 Bot 继续以 Telegram Adapter 与 `self_id` selector 严格绑定；省略 Bot 时可以选择任意兼容 Telegram Bot。正数 chat ID 生成私聊 Topic Target，负数生成群 Topic Target。Topic 是否存在、是否关闭以及发送权限仍由平台在运行时判断。

以下形状明确拒绝：Discord 的 Guild、Category、Voice 等非 `private`/`channel_text` Scene，QQClient 的非 `private`/`group` Scene，裸 `Telegram` 的 `guild`（含 Topic `parent_scene_ref`）及其他非 `private`/`group` Scene，`Telegram:<chat_id>` 的 `UserRef` 或非 `channel_text` Scene，QQ 群成员 `UserRef`，QQ `guild` 场景（含根场景与子频道 `parent_scene_ref`）、QQ 频道私信 Scene 与其他非 `private`/`group`/`channel_text` 的 QQAPI Scene，裸 `QQAPI` 或未知 `QQAPI:*` namespace，飞书与 Lark 的非 `private`/`group` Scene（及作用域不匹配的 `Feishu`/`Lark` namespace），以及所有尚未验证 namespace。这里的拒绝只说明当前 Alconna 集成不能从 Ref 构造受支持目标，不影响 Ref 本身的合法性与 codec。

## 为什么先限制来源

输出 Ref 不保存 Adapter。只要 UniRef 接受某个新来源，就等于承诺该来源与相同 namespace 下现有 Ref 使用兼容
ID。默认拒绝可以让支持范围按证据增量扩大，而不会先生成之后难以迁移的持久化键。

新增来源时至少核对：

1. Uninfo 实际填入 `user.id`、`scene.id`、`scene.type` 和 parent 的字段；
2. 平台文档声明的 User、Scene ID family 与各自唯一范围；
3. 不同应用或实例是否可能产生相同裸 ID，从而要求在持久化 namespace 中加入 authority；
4. 与已支持 Adapter 是否产生相同语义和规范字符串；
5. 正常场景、局部 ID 场景和拒绝路径的自动化测试。

这些检查分别作用于 User 与 Scene。一个 Session 不是一个统一的身份域：用户 ID 可能是应用级 OpenID，
场景 ID 则可能是平台级 Chat ID；二者应分别解析 namespace，不能先计算一个 Session scope 再复用于两个 Ref。

## 暂缓

| 来源 | 暂缓原因 |
|---|---|
| QQAPI 剩余形状 | Guild 根场景、频道 lifecycle/delete 与频道私信事件仍缺各自相等域或完整场景契约；论坛事件在 Uninfo 0.11.1 中没有 Session |
| 微信公众号 | OpenID 明确按公众号 AppID 隔离；Uninfo 已提取该字段，但尚未验证真实事件与发送 |
| Satori | 仍需分别核对各 platform 与原生 Adapter 的 ID 兼容性 |
| OneBot V12 | `platform` 可以改变 ID 语义，不能把协议名本身当作身份范围 |
| Mirai 等 QQClient 来源 | 很可能兼容 QQ 号和群号，但尚未逐个核对 Uninfo 提取与边界事件 |
| 其他 Uninfo Adapter/scope | 尚未进入首批审计 |

Kritor 不属于暂缓项。其协议与 NoneBot Adapter 均已封档，项目明确不接入，也不为其 UID、tiny_id、群临时
会话或 QQ 频道维护持久化身份与 Target 转换。

### QQAPI 为什么只能按实体与事件形状接入

Uninfo 0.11.1 把 QQ Adapter 的所有事件标为 `QQAPI` scope，但实际用户字段随场景变化：频道使用
`author.id`，C2C 使用 `user_openid`，群聊使用 `member_openid`；场景也分别来自 guild/channel ID、
`user_openid` 或 `group_openid`。NoneBot QQ Adapter 1.7.2 的 `bot.self_id` 是应用 AppID，腾讯维护的
QQ 身份机制明确不同 Bot 得到的用户与群 OpenID 都不同，所以 C2C 用户和群 Scene 都必须让 AppID 参与
namespace；同一 Bot 在不同群中得到的同一用户 `member_openid` 也不同，因此群 User 的 namespace 必须
包含群坐标，不能与 C2C 或其他群的 UserRef 直接比较。

只加入 AppID 仍不足以把 QQAPI 当成一个统一来源：当前没有证据证明 `author.id`、`user_openid` 与
`member_openid` 可互换，而 Uninfo 提取出来的 `User.id` 也没有保留事件里可能出现的 `union_openid`。
因此当前实现只接受以下能闭合的规则：

- C2C User 与 private Scene 都来自 `user_openid`；User 使用 `QQAPI:<QQ AppID>:c2c`，Scene 使用
  `QQAPI:<QQ AppID>`；
- 群 User 来自 `member_openid`，使用 `QQAPI:<QQ AppID>:group:<group_openid>` namespace；它只与同 App、
  同群的成员比较，也不能转换为私聊 Target；
- 群 Scene 来自 `group_openid`，使用 `QQAPI:<QQ AppID>` namespace；
- 公开文字子频道 User 来自 `author.id` / `resolved.user_id`，使用
  `QQAPI:<QQ AppID>:guild:<guild_id>` namespace；Scene 来自 `channel_id`，使用 `QQAPI:<QQ AppID>`。只接受
  `MessageCreateEvent`、`AtMessageCreateEvent` 和 `chat_type=0, scene="guild"` 的按钮事件。`guild_id` 必须
  与 Session parent 一致；它限定 UserRef，但不进入子频道自身的 SceneRef（仅在读取 `parent_scene_ref` 时作为 `guild` 父场景的 `id`）。

这不是“QQAPI namespace 加入白名单”，而是同一个 `(QQ, QQAPI)` 来源分别运行 User 和 Scene policy。测试中的
基于真实 QQ Adapter 事件类构造的 `C2CMessageCreateEvent`、`GroupMessageCreateEvent`、`GroupAtMessageCreateEvent`、公开频道普通/At
消息与三类按钮 `InteractionCreateEvent` 合成 fixture
已经先经过 Uninfo 0.11.1 fetcher，再验证上述成功和拒绝路径，包括群成员跨 App、跨群隔离与 Target 拒绝，
以及频道用户跨子频道复用、跨 Guild/App 隔离与频道私信 Target。
按钮事件还会把原始 `application_id` 与当前
Bot AppID 比较，不匹配时 UserRef 和 SceneRef 都拒绝。

Uninfo 0.11.1 的 Session cache 只使用 `event.get_session_id()`，不包含 Bot/AppID；两个 App 收到同值 OpenID
时，后一个 App 会拿到前一个 App 的缓存 Session。UniRef 不恢复这种跨 App 命中：无论是否提供 Event，
`bot.self_id != session.self_id` 都会导致提取失败。原始 Event 只用于已支持 QQAPI 事件的 ID family、scene shape
与 `application_id` 校验。

Target 测试模拟了两条容易漏掉的运行时分支：namespace 所属 App A 不在线而 App B 在线，以及非 QQ Bot 使用
与 App A 相同的文本 self_id。两者都必须由组合 selector 拒绝；只有 QQ Adapter 与 AppID 同时
匹配的候选才能被选中。

这个保护覆盖 Target 的自动选择，以及显式传给 `ref_to_target(ref, bot=...)` 的 Bot。Alconna 的
`target.send(..., bot=...)` 是更底层的执行者 override，会跳过 `Target.select()`；调用方若在转换后另行传入
不同 Bot，就同时绕过了 selector。安全用法是让 Target 自动选择，或把执行 Bot 交给 `ref_to_target()` 验证后，
发送时不再替换。

Alconna `Target.dump()` 也不序列化 selector。QQAPI Target 不应 dump 后作为 authority-safe 地址长期保存；应
持久化 UniRef 编码，并在每次使用时通过 `UserRef.decode()` / `SceneRef.decode()` → `ref_to_target()` 重建 selector。这与 [ADR-0001](../adr/0001-adopt-minimal-entity-ref-protocol.md) 中
“Ref 是持久化数据、Target 是运行时派生物”的边界一致。

`Target.__eq__`、`verify()` 与 `__hash__` 也不比较 selector。两个 AppID 不同、目标文本 ID 相同的 QQAPI
Target 可能相等并具有相同 hash；这不表示对应 Ref 相等。去重、字典键和持久化比较必须使用 UserRef/
SceneRef，Target 只用于当次自动 Bot 选择与发送。

QQ 频道私信进一步说明不能用 `scene_path` 猜测 Scene identity：Uninfo 保存的 Scene 是
`channel_id + parent guild`，但 private `scene_path` 使用 `guild_id + user.id`。本次只从已验证的公开频道事件
生成以 `guild_id` 限定 namespace、以 `user.id` 作为 ID 的 UserRef，并用它恢复主动私信所需的 recipient
与 source guild；频道私信 SceneRef 继续拒绝。

### Feishu 与 Lark 的已实现边界

Uninfo 0.11.1 对 Feishu Adapter 用户统一取 `sender_id.open_id`，群场景取 `chat_id`，私聊场景取用户 `open_id`。
飞书国内版（`is_lark=False`）与 Lark 海外版（`is_lark=True`）共用同一个 NoneBot Feishu Adapter 与 Uninfo
`Feishu` scope，但分属相互独立的产品与数据空间，因此 UniRef 分别以 `Feishu` 与 `Lark` 作为产品命名空间：

- `open_id` 是应用内用户标识，因此 User 与 private Scene 分别使用 `Feishu:<AppID>` 与 `Lark:<AppID>`；
- `chat_id` 是各自产品空间内群聊本身的唯一标识，既有群可以添加应用机器人，因此 group Scene 分别使用不含 AppID 的
  `Feishu` 与 `Lark`。

当前只接入 `open_id` 一种用户 ID，不在 namespace 中重复写入 `open-id`；group Scene 已由 `SceneRef.type`
表明是群，同样无需额外段。机器人必须在群内才能发送属于 membership/可达性，不改变 Scene 相等性。

当前只接受 Feishu Adapter 2.7.2 的具体 `GroupMessageEvent` 与 `PrivateMessageEvent`，并验证事件 header AppID、
Session user/scene、type 与 parent。Bot 配置必须能明确验证布尔值 `bot_config.is_lark`，且不得设置自定义
`bot_config.api_base`：非 `None` 视为私有化或自定义部署端点，不能保证与官方飞书或 Lark 属于同一身份域，提取和
Target 路由均显式拒绝；未提供 `api_base` 属性的简化配置对象按 `None` 处理。

### 微信公众号与 Satori 提供的对照

微信公众号是更明确的 app-local 案例：Uninfo 0.11.1 以 `FromUserName` 作为用户和私聊场景 ID，微信官方
明确同一用户面对不同服务号会得到不同 OpenID，而同一微信开放平台账号下可另用 UnionID 关联。因此 OpenID
namespace 必须包含公众号 AppID；UnionID 若将来可用，应属于另一 namespace，不能与 OpenID 自动视为相等。

Satori 则直接把 `login.platform` 定义为 ID namespace，说明 platform 与 Adapter 的职责不同。不过，
Satori platform 是否与同名原生 Adapter 保留相同 ID 语义仍需逐项验证；提取时也应读取精确平台值，而不是
只依赖可能更粗的 Uninfo Session scope。

这些案例共同说明不需要新增公开 Ref 类。当前实现先验证 Adapter/scope 与 Event 来源，再只构造匹配平台的
一份私有 identity policy；Target 平台 resolver 也只通过静态列表编排。只有未来存在真实第三方注册需求时，
才有理由评估公开 Registry。

## 依据

- [OneBot 11 公开 API](https://github.com/botuniverse/onebot-11/blob/master/api/public.md)把 `user_id` 定义为
  QQ 号、`group_id` 定义为群号。
- [Telegram Bot API](https://core.telegram.org/bots/api)把 User ID 与 Chat ID 定义为各自实体的唯一标识；
  [TDLib messageThreadInfo](https://core.telegram.org/tdlib/docs/classtd_1_1td__api_1_1message_thread_info.html)
  明确 thread ID 只在 chat 内唯一。
- [Discord API Reference](https://docs.discord.com/developers/reference)说明 Snowflake ID 在 Discord 范围内
  唯一；Uninfo 0.11.1 使用 User、Guild 和 Channel 的这些 ID。
- [Uninfo 0.11.1 QQ fetcher](https://github.com/RF-Tar-Railt/nonebot-plugin-uninfo/blob/v0.11.1/src/nonebot_plugin_uninfo/adapters/qq/main.py)、
  [Milky fetcher](https://github.com/RF-Tar-Railt/nonebot-plugin-uninfo/blob/v0.11.1/src/nonebot_plugin_uninfo/adapters/milky/main.py)
  与 [Feishu fetcher](https://github.com/RF-Tar-Railt/nonebot-plugin-uninfo/blob/v0.11.1/src/nonebot_plugin_uninfo/adapters/feishu/main.py)
  说明了各场景实际写入 Session 的 ID 字段。
- [NoneBot QQ Adapter 1.7.2](https://github.com/nonebot/adapter-qq/blob/v1.7.2/nonebot/adapters/qq/adapter.py)
  和 [Feishu Adapter 2.7.2](https://github.com/nonebot/adapter-feishu/blob/v2.7.2/nonebot/adapters/feishu/adapter.py)
  分别显示 Bot 以配置中的应用 ID 建立；[腾讯维护的 QQ Bot 集成](https://github.com/tencent-connect/openclaw-qqbot/blob/main/README.zh.md)
  明确不同 Bot 的用户 OpenID 不可混用。
- [QQ 机器人唯一身份机制](https://github.com/tencent-connect/bot-docs/blob/main/docs/develop/api-v2/dev-prepare/unique-id.md)
  明确 AppID 与 user/group/member OpenID 的相等范围；[腾讯 QQ Bot Node SDK ReplyTarget](https://github.com/tencent-connect/qqbot-nodejs/blob/main/src/QQBot.ts)
  与[腾讯维护的 OpenClaw QQ Bot 多账户目标](https://github.com/tencent-connect/openclaw-qqbot/blob/main/README.zh.md#%EF%B8%8F-%E8%BF%9B%E9%98%B6%E9%85%8D%E7%BD%AE)
  展示了 account、目标种类与原始 ID 的分离。
- [QQ 机器人运营规范](https://github.com/tencent-connect/bot-docs/blob/main/docs/business/README.md)
  约束用户数据的采集、存储、用途披露与删除。
- 腾讯维护的 QQ Bot Node SDK 中，[子频道查询](https://github.com/tencent-connect/bot-node-sdk/blob/main/src/openapi/v1/channel.ts)
  与[公开频道消息发送](https://github.com/tencent-connect/bot-node-sdk/blob/main/src/openapi/v1/message.ts)均只使用
  `channelID` 定位目标；Guild ID 因此保留为事件上下文与交叉验证字段，不进入子频道 Ref。
- [Alconna 0.62.1 QQ exporter](https://github.com/nonebot/plugin-alconna/blob/0.62.1/src/nonebot_plugin_alconna/uniseg/adapters/qq/exporter.py)
  与[腾讯 botpy 私信 API](https://github.com/tencent-connect/botpy/blob/master/botpy/api.py)都用接收用户 ID 与源
  Guild 创建频道私信会话。
- [飞书用户资源介绍](https://open.feishu.cn/document/server-docs/contact-v3/user/field-overview)定义了
  `open_id`、`union_id` 与 `user_id` 的不同相等域；[群组管理概述](https://open.feishu.cn/document/server-docs/group/chat/intro?lang=zh-CN)
  定义 `chat_id` 为群聊的唯一标识。
- [微信公众号 UnionID 机制说明](https://developers.weixin.qq.com/doc/offiaccount/User_Management/Get_users_basic_information_UnionID.html)
  明确 OpenID 按公众号 AppID 隔离，UnionID 按微信开放平台账号统一。
- [Satori 内部机制](https://satori.chat/zh-CN/advanced/internal.html)明确 `platform` 是 ID namespace，并要求
  同一 namespace 内的资源 ID 唯一。
