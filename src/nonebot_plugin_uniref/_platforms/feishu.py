from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from nonebot.adapters import Event
from nonebot_plugin_uninfo import SceneType, Uninfo

from ..exceptions import RefUnavailableError
from ..refs import SceneRef, UserRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target

_FEISHU_NAMESPACE_PREFIX = "Feishu"


@dataclass(frozen=True, slots=True)
class _FeishuEventFacts:
    app_id: str
    user_id: str
    scene_id: str
    scene_type: SceneType


@dataclass(frozen=True, slots=True)
class _FeishuTargetRoute:
    adapter_name: str
    target_scope: str
    channel: bool
    private: bool
    selector: Callable[[Target, Bot], Awaitable[bool]]
    parent_id: str = ""


def _validate_value(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value:
        raise ValueError(f"{name} must not be empty")
    return value


def _build_feishu_app_namespace(app_id: str) -> str:
    app_id = _validate_value(app_id, "Feishu AppID")
    return f"{_FEISHU_NAMESPACE_PREFIX}:{app_id}"


def _parse_feishu_app_namespace(value: str) -> str:
    prefix = f"{_FEISHU_NAMESPACE_PREFIX}:"
    if not value.startswith(prefix):
        raise ValueError("invalid app-local Feishu identity namespace")
    return _validate_value(value.removeprefix(prefix), "Feishu AppID")


def _validate_domestic_feishu_bot(bot: Bot) -> None:
    adapter_name = bot.adapter.get_name()
    if adapter_name != "Feishu":
        raise ValueError(
            f"bot adapter {adapter_name!r} cannot route a ref requiring 'Feishu'"
        )
    is_lark = getattr(getattr(bot, "bot_config", None), "is_lark", None)
    if is_lark is not False:
        if is_lark is True:
            raise RefUnavailableError("Lark identity is not supported")
        raise RefUnavailableError("cannot verify whether the Feishu Bot is a Lark Bot")


def _feishu_selector(
    app_id: str | None,
) -> Callable[[Target, Bot], Awaitable[bool]]:
    async def selector(_: Target, candidate: Bot) -> bool:
        try:
            _validate_domestic_feishu_bot(candidate)
        except (AttributeError, TypeError, ValueError):
            return False
        return app_id is None or candidate.self_id == app_id

    return selector


def _resolve_feishu_target_route(
    ref: UserRef | SceneRef,
    bot: Bot | None,
) -> _FeishuTargetRoute | None:
    if ref.namespace != _FEISHU_NAMESPACE_PREFIX and not ref.namespace.startswith(
        f"{_FEISHU_NAMESPACE_PREFIX}:"
    ):
        return None

    if isinstance(ref, UserRef) or (
        isinstance(ref, SceneRef) and ref.type == "private"
    ):
        try:
            app_id = _parse_feishu_app_namespace(ref.namespace)
        except ValueError as error:
            raise ValueError(
                f"namespace {ref.namespace!r} is not a valid app-local Feishu "
                "identity namespace"
            ) from error
        private = True
    elif isinstance(ref, SceneRef) and ref.type == "group":
        if ref.namespace != _FEISHU_NAMESPACE_PREFIX:
            raise ValueError(
                f"namespace {ref.namespace!r} is not a valid Feishu group identity "
                "namespace"
            )
        app_id = None
        private = False
    else:
        raise ValueError(
            f"scene type {ref.type!r} is not a supported Feishu send target"
        )

    selector_app_id = app_id
    if bot is not None:
        _validate_domestic_feishu_bot(bot)
        if app_id is not None and bot.self_id != app_id:
            raise ValueError(
                f"bot self_id {bot.self_id!r} cannot route a Feishu ref for "
                f"AppID {app_id!r}"
            )
        selector_app_id = bot.self_id

    return _FeishuTargetRoute(
        adapter_name="Feishu",
        target_scope="Feishu",
        channel=False,
        private=private,
        selector=_feishu_selector(selector_app_id),
    )


def _resolve_feishu_event_facts(event: Event | None) -> _FeishuEventFacts | None:
    if event is None:
        return None

    try:
        from nonebot.adapters.feishu.event import (
            GroupMessageEvent,
            PrivateMessageEvent,
        )
    except ModuleNotFoundError as error:
        if error.name and error.name.startswith("nonebot.adapters.feishu"):
            return None
        raise

    if type(event) not in (GroupMessageEvent, PrivateMessageEvent):
        return None

    message_event = cast("GroupMessageEvent | PrivateMessageEvent", event)
    app_id = _validate_value(message_event.header.app_id, "Feishu event AppID")
    user_id = _validate_value(message_event.get_user_id(), "Feishu sender open_id")
    if type(event) is GroupMessageEvent:
        return _FeishuEventFacts(
            app_id=app_id,
            user_id=user_id,
            scene_id=_validate_value(
                message_event.event.message.chat_id,
                "Feishu chat_id",
            ),
            scene_type=SceneType.GROUP,
        )
    return _FeishuEventFacts(
        app_id=app_id,
        user_id=user_id,
        scene_id=user_id,
        scene_type=SceneType.PRIVATE,
    )


def _validate_feishu_event(
    app_id: str,
    session: Uninfo,
    facts: _FeishuEventFacts,
    scene_type: SceneType,
) -> None:
    if facts.app_id != app_id:
        raise ValueError("Feishu event AppID does not match the current Bot")
    if (
        session.user.id != facts.user_id
        or session.scene.id != facts.scene_id
        or scene_type != facts.scene_type
        or session.scene.parent is not None
    ):
        raise ValueError("Feishu event facts do not match the Uninfo session shape")


def _resolve_feishu_user_namespace(
    app_id: str,
    session: Uninfo,
    event: Event | None,
    event_facts: _FeishuEventFacts | None,
    scene_type: SceneType,
) -> str:
    if event is not None:
        if event_facts is None:
            raise RefUnavailableError(
                f"unsupported Feishu event for persistent identity: {type(event)!r}"
            )
        _validate_feishu_event(app_id, session, event_facts, scene_type)
    elif (
        scene_type not in (SceneType.PRIVATE, SceneType.GROUP)
        or session.scene.parent is not None
        or (scene_type == SceneType.PRIVATE and session.scene.id != session.user.id)
    ):
        raise RefUnavailableError(
            "unsupported Feishu scene shape for persistent user identity"
        )
    return _build_feishu_app_namespace(app_id)


def _resolve_feishu_scene_namespace(
    app_id: str,
    session: Uninfo,
    event: Event | None,
    event_facts: _FeishuEventFacts | None,
    scene_type: SceneType,
) -> str:
    if event is not None:
        if event_facts is None:
            raise RefUnavailableError(
                f"unsupported Feishu event for persistent identity: {type(event)!r}"
            )
        _validate_feishu_event(app_id, session, event_facts, scene_type)
    elif (
        scene_type not in (SceneType.PRIVATE, SceneType.GROUP)
        or session.scene.parent is not None
        or (scene_type == SceneType.PRIVATE and session.scene.id != session.user.id)
    ):
        raise RefUnavailableError(
            "unsupported Feishu scene shape for persistent identity"
        )

    if scene_type == SceneType.PRIVATE:
        return _build_feishu_app_namespace(app_id)
    return _FEISHU_NAMESPACE_PREFIX
