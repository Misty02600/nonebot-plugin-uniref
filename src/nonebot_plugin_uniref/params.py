from collections.abc import Callable
from typing import Annotated, TypeAlias, TypeVar

from nonebot.adapters import Bot, Event
from nonebot.exception import SkippedException
from nonebot.params import Depends
from nonebot_plugin_uninfo import Session
from nonebot_plugin_uninfo.params import get_session

from ._platforms.context import _get_ref_context, _RefContext
from .exceptions import RefUnavailableError
from .refs import SceneRef, UserRef

_EventSession: TypeAlias = Annotated[Session | None, Depends(get_session)]
_T = TypeVar("_T")


def get_user_ref(
    bot: Bot,
    session: Session,
    event: Event | None = None,
) -> UserRef:
    """为当前 Uninfo Session 的主用户生成引用。

    Note:
        该入口固定读取 ``session.user``。它在消息事件中通常是发送者，
        在通知事件中也可能是被操作对象或 Bot，并不表示 operator 等任意角色。

    Raises:
        RefUnavailableError: 当前一致的上下文不足以生成稳定用户引用。
        ValueError: 身份字段无效，或 Bot、Session 与 Event 的事实互相矛盾。
        TypeError: 身份字段类型无效。
    """
    return _get_ref_context(bot, session, event).user(session.user.id)


def get_scene_ref(
    bot: Bot,
    session: Session,
    event: Event | None = None,
) -> SceneRef:
    """为当前 Uninfo Session 的场景生成引用。

    Raises:
        RefUnavailableError: 当前一致的上下文不足以生成稳定场景引用。
        ValueError: 身份字段无效，或 Bot、Session 与 Event 的事实互相矛盾。
        TypeError: 身份字段类型无效。
    """
    return _get_ref_context(bot, session, event).scene(session.scene.id)


def _resolve_event_dependency(
    factory: Callable[[Bot, Session, Event | None], _T],
    bot: Bot,
    session: Session | None,
    event: Event | None,
) -> _T:
    if session is None:
        raise SkippedException
    try:
        return factory(bot, session, event)
    except RefUnavailableError:
        raise SkippedException from None


def _event_ref_context(
    bot: Bot,
    session: _EventSession,
    event: Event | None = None,
) -> _RefContext:
    return _resolve_event_dependency(_get_ref_context, bot, session, event)


def _event_user_ref(
    bot: Bot,
    session: _EventSession,
    event: Event | None = None,
) -> UserRef:
    return _resolve_event_dependency(get_user_ref, bot, session, event)


def _event_scene_ref(
    bot: Bot,
    session: _EventSession,
    event: Event | None = None,
) -> SceneRef:
    return _resolve_event_dependency(get_scene_ref, bot, session, event)


RefContext: TypeAlias = Annotated[_RefContext, Depends(_event_ref_context)]
EventUserRef = Annotated[UserRef, Depends(_event_user_ref)]
EventSceneRef = Annotated[SceneRef, Depends(_event_scene_ref)]
