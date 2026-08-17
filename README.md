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

需要转换为 Alconna `Target` 时安装可选依赖：

```console
pip install "nonebot-plugin-uniref[alconna]"
```

## 使用

### 获取事件中的 Ref

```python
from nonebot_plugin_uniref import EventSceneRef, EventUserRef


@matcher.handle()
async def handle(user: EventUserRef, scene: EventSceneRef): ...
```

也可以直接调用 `get_user_ref(bot, session)` 和 `get_scene_ref(bot, session)`。

### 编码与恢复 Ref

```python
from nonebot_plugin_uniref import UserRef, decode_ref, encode_ref

ref = UserRef(scope="QQClient", id="123")
value = encode_ref(ref)

assert decode_ref(value) == ref
```

### 构造 Alconna Target

```python
from nonebot_plugin_uniref import decode_ref, to_target

ref = decode_ref("uniref:v1:scene:QQClient:group:456")
target = to_target(ref, bot=bot)
```

`to_target()` 只构造发送地址，不保证 Bot 当前在线、具有权限或能够触达目标。

## 模型定义

### `UserRef`

| 属性 | 类型 | 含义 |
| --- | --- | --- |
| `scope` | str | 用户 ID 所属的身份范围 |
| `id` | str | 用户在该范围内的 ID |

### `SceneRef`

| 属性 | 类型 | 含义 |
| --- | --- | --- |
| `scope` | str | 场景 ID 所属的身份范围 |
| `type` | str | 场景类型 |
| `id` | str | 场景在该范围内的完整 ID |

Ref 不绑定 Bot，也不是数据库行引用。业务数据需要按 Bot 隔离时，应由业务插件自行加入 Bot 维度。

## 支持的 Adapter

- [x] OneBot V11
- [x] Telegram
- [x] Discord

该列表表示已验证的自动提取与 Target 转换范围，不限制直接构造 Ref 或使用 codec。详细边界见
[平台支持说明](docs/architecture/platform-support.md)。

## 相关项目

- [nonebot-plugin-uninfo](https://github.com/RF-Tar-Railt/nonebot-plugin-uninfo)：提供统一的事件会话信息
- [nonebot-plugin-alconna](https://github.com/nonebot/plugin-alconna)：提供跨平台消息目标与消息发送
