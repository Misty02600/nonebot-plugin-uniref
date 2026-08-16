from typing import Annotated

from nonebot.adapters import Bot
from nonebot.params import Depends
from nonebot_plugin_uninfo import SceneType, SupportAdapter, SupportScope, Uninfo

from .refs import SceneRef, UserRef

_SCENE_TYPES = {
    SceneType.PRIVATE: "private",
    SceneType.GROUP: "group",
    SceneType.GUILD: "guild",
    SceneType.CHANNEL_TEXT: "channel_text",
    SceneType.CHANNEL_CATEGORY: "channel_category",
    SceneType.CHANNEL_VOICE: "channel_voice",
}

_VERIFIED_IDENTITY_SOURCES = frozenset(
    {
        (SupportAdapter.onebot11.value, SupportScope.qq_client.value),
        (SupportAdapter.telegram.value, SupportScope.telegram.value),
        (SupportAdapter.discord.value, SupportScope.discord.value),
    }
)


def _validate_source_value(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"Uninfo session {name} must be a string")
    if not value:
        raise ValueError(f"Uninfo session {name} must not be empty")
    return value


def _resolve_scope(bot: Bot, session: Uninfo) -> str:
    """从当前事件上下文得到可持久化的 ID 范围。

    Args:
        bot: 产生当前事件的 Bot。
        session: Uninfo 提取的当前会话。

    Returns:
        不依赖当前连接生命周期的平台或实例范围。

    Raises:
        ValueError: Bot 与会话不匹配，或 Adapter 与 scope 的组合尚未验证。
        TypeError: 会话中的 Adapter 或 scope 不是字符串。
    """
    if bot.self_id != session.self_id:
        raise ValueError("Bot does not match the Uninfo session")

    adapter = _validate_source_value(
        session.adapter.value
        if isinstance(session.adapter, SupportAdapter)
        else session.adapter,
        "adapter",
    )
    scope = _validate_source_value(
        session.scope.value
        if isinstance(session.scope, SupportScope)
        else session.scope,
        "scope",
    )

    if (adapter, scope) not in _VERIFIED_IDENTITY_SOURCES:
        raise ValueError(
            f"Uninfo adapter/scope pair ({adapter!r}, {scope!r}) has not been "
            "verified for persistent identity"
        )

    return scope


def get_user_ref(bot: Bot, session: Uninfo) -> UserRef:
    return UserRef(scope=_resolve_scope(bot, session), id=session.user.id)


def _resolve_scene_id(scope: str, session: Uninfo, scene_type: SceneType) -> str:
    if scope == SupportScope.telegram.value and scene_type == SceneType.CHANNEL_TEXT:
        raise ValueError(
            "Telegram topic scene IDs are local to their parent chat and are "
            "not supported"
        )
    return session.scene.id


def get_scene_ref(bot: Bot, session: Uninfo) -> SceneRef:
    """从当前事件提取可持久化的场景引用。

    Args:
        bot: 产生当前事件的 Bot。
        session: Uninfo 提取的当前会话。

    Returns:
        包含完整场景身份的引用。

    Raises:
        ValueError: 场景类型不受支持，或现有信息不足以形成无碰撞的场景身份。
    """
    try:
        uninfo_scene_type = SceneType(session.scene.type)
        scene_type = _SCENE_TYPES[uninfo_scene_type]
    except (KeyError, ValueError) as error:
        raise ValueError(
            f"unsupported Uninfo scene type: {session.scene.type!r}"
        ) from error
    scope = _resolve_scope(bot, session)
    return SceneRef(
        scope=scope,
        type=scene_type,
        id=_resolve_scene_id(scope, session, uninfo_scene_type),
    )


EventUserRef = Annotated[UserRef, Depends(get_user_ref)]
EventSceneRef = Annotated[SceneRef, Depends(get_scene_ref)]
