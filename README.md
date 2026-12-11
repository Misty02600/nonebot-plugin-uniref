<div align="center">

  <a href="https://nonebot.dev/">
    <img src="https://nonebot.dev/logo.png" width="200" height="200" alt="nonebot">
  </a>

# nonebot-plugin-uniref

_✨ [NoneBot2](https://github.com/nonebot/nonebot2) 可持久化的跨平台实体引用插件 ✨_

<p align="center">
  <img src="https://img.shields.io/github/license/Misty02600/nonebot-plugin-uniref" alt="license">
  <img src="https://img.shields.io/badge/python-3.11+-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/nonebot-2.5.0+-red.svg" alt="NoneBot">
  <a href="https://pypi.org/project/nonebot-plugin-uniref">
    <img src="https://badgen.net/pypi/v/nonebot-plugin-uniref" alt="pypi">
  </a>
</p>

</div>

本插件提供可比较、可序列化的 `UserRef` 与 `SceneRef`，用于在 NoneBot 插件中持久化用户和场景身份。

## 安装

- 使用 nb-cli

```console
nb plugin install nonebot-plugin-uniref
```

- 使用 pip

```console
pip install nonebot-plugin-uniref
```

## 使用

### 从事件上下文获取和构造 Ref

```python
from nonebot import require

require("nonebot_plugin_alconna")
require("nonebot_plugin_uniref")

from nonebot_plugin_alconna import At, UniMsg
from nonebot_plugin_uniref import RefContext


@matcher.handle()
async def handle(message: UniMsg, refs: RefContext):
    user = refs.user_ref
    scene = refs.scene_ref

    # 获取被 At 用户的 UserRef
    user_ids = [at.target for at in message[At] if at.flag == "user"]
    users = [refs.build_user_ref(user_id) for user_id in user_ids]

    # 有父场景时优先取父场景作为数据场景键
    data_scene = refs.parent_scene_ref or scene
```

> 注：受限于平台协议，Telegram（`@username`）与 QQ 官方群聊的 `at.target` 并非用户 ID，不能直接用于构造 `UserRef`。

### 编码与恢复 Ref

```python
from nonebot_plugin_uniref import UserRef

ref = UserRef(namespace="QQClient", id="123")
value = ref.encode()

assert value == "user:QQClient:123"
assert UserRef.decode(value) == ref
```

### 构造 Alconna Target

```python
from nonebot_plugin_alconna import UniMessage
from nonebot_plugin_uniref import SceneRef, ref_to_target

ref = SceneRef.decode("scene:QQClient:group:456")
target = ref_to_target(ref)  # 指定发送账号时传入 bot=bot
await UniMessage("hello").send(target=target)
```

## 模型定义

### `UserRef`

| 属性        | 类型 | 含义                       |
| ----------- | ---- | -------------------------- |
| `namespace` | str  | 用户 ID 所属的身份命名空间 |
| `id`        | str  | 用户 ID                    |

### `SceneRef`

| 属性        | 类型        | 含义                       |
| ----------- | ----------- | -------------------------- |
| `namespace` | str         | 场景 ID 所属的身份命名空间 |
| `type`      | `SceneKind` | UniRef 定义的场景种类      |
| `id`        | str         | 场景 ID                    |

`SceneKind` 对应 Uninfo 的 `SceneType`，包含 `private`、`group`、`guild`、`channel_text`、`channel_category` 和 `channel_voice`。

## 支持的 Adapter

### `UserRef`

| Adapter / 场景    | `namespace`                          | `id`            |
| ----------------- | ------------------------------------ | --------------- |
| OneBot V11、Milky | `QQClient`                           | QQ 号           |
| Telegram          | `Telegram`                           | User ID         |
| Discord           | `Discord`                            | User Snowflake  |
| QQ C2C            | `QQAPI:<AppID>:c2c`                  | `user_openid`   |
| QQ 群聊           | `QQAPI:<AppID>:group:<group_openid>` | `member_openid` |
| QQ 公开文字子频道 | `QQAPI:<AppID>:guild:<guild_id>`     | 频道用户 ID     |
| 飞书（国内版）    | `Feishu:<AppID>`                     | `open_id`       |
| Lark（海外版）    | `Lark:<AppID>`                       | `open_id`       |

### `SceneRef`

| Adapter / 场景     | `namespace`          | `type`                        | `id`           |
| ------------------ | -------------------- | ----------------------------- | -------------- |
| OneBot V11、Milky  | `QQClient`           | `private` / `group`           | QQ 号 / 群号   |
| Telegram           | `Telegram`           | `private` / `group`           | Chat ID        |
| Telegram Topic     | `Telegram:<chat_id>` | `channel_text`                | Thread ID      |
| Discord            | `Discord`            | `private` / `guild` / Channel | Snowflake      |
| QQ C2C             | `QQAPI:<AppID>`      | `private`                     | `user_openid`  |
| QQ 群聊            | `QQAPI:<AppID>`      | `group`                       | `group_openid` |
| QQ 公开文字子频道  | `QQAPI:<AppID>`      | `channel_text`                | `channel_id`   |
| 飞书（国内版）私聊 | `Feishu:<AppID>`     | `private`                     | `open_id`      |
| 飞书（国内版）群聊 | `Feishu`             | `group`                       | `chat_id`      |
| Lark（海外版）私聊 | `Lark:<AppID>`       | `private`                     | `open_id`      |
| Lark（海外版）群聊 | `Lark`               | `group`                       | `chat_id`      |

> 注：Telegram Topic 与 QQ 公开文字子频道的 `parent_scene_ref` 类型均为 `guild`，分别对应 `Telegram` + Chat ID 与 `QQAPI:<AppID>` + `guild_id`（不可用于 `ref_to_target`）。
