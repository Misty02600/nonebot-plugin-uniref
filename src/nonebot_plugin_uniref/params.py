from typing import Annotated, TypeAlias

from nonebot.adapters import Bot, Event
from nonebot.params import Depends
from nonebot_plugin_uninfo import Uninfo

from ._ref_context import _get_ref_context, _RefContext
from .refs import SceneRef, UserRef

RefContext: TypeAlias = Annotated[_RefContext, Depends(_get_ref_context)]


def get_user_ref(
    bot: Bot,
    session: Uninfo,
    event: Event | None = None,
) -> UserRef:
    """为当前 Uninfo Session 的主用户生成引用。

    Note:
        该入口固定读取 ``session.user``。它在消息事件中通常是发送者，
        在通知事件中也可能是被操作对象或 Bot，并不表示 operator 等任意角色。
    """
    return _get_ref_context(bot, session, event).user(session.user.id)


def get_scene_ref(
    bot: Bot,
    session: Uninfo,
    event: Event | None = None,
) -> SceneRef:
    """为当前 Uninfo Session 的场景生成引用。"""
    return _get_ref_context(bot, session, event).scene(session.scene.id)


EventUserRef = Annotated[UserRef, Depends(get_user_ref)]
EventSceneRef = Annotated[SceneRef, Depends(get_scene_ref)]
