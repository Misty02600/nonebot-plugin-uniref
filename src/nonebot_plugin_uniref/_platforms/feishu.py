from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import TYPE_CHECKING, Any, cast

from nonebot.adapters import Event
from nonebot_plugin_uninfo import SceneType, Session

from ..exceptions import RefUnavailableError
from ..refs import SceneKind, SceneRef, UserRef
from ._types import (
    _IdentityPolicy,
    _resolve_scene_type,
    _TargetRoute,
    _validate_value,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target

_FEISHU_NAMESPACE = "Feishu"
_LARK_NAMESPACE = "Lark"


@dataclass(frozen=True, slots=True)
class _FeishuEventFacts:
    app_id: str
    user_id: str
    scene_id: str
    scene_type: SceneType


def _build_feishu_app_namespace(product: str, app_id: str) -> str:
    app_id = _validate_value(app_id, f"{product} AppID")
    return f"{product}:{app_id}"


def _parse_feishu_app_namespace(value: str, product: str) -> str:
    prefix = f"{product}:"
    if not value.startswith(prefix):
        raise ValueError(f"invalid app-local {product} identity namespace")
    return _validate_value(value.removeprefix(prefix), f"{product} AppID")


def _validate_feishu_bot(
    bot: Bot,
    *,
    expected_is_lark: bool | None = None,
) -> str:
    """校验 Feishu Adapter Bot 的产品区域与默认端点，返回对应产品命名空间。"""
    adapter_name = bot.adapter.get_name()
    if adapter_name != "Feishu":
        raise ValueError(
            f"bot adapter {adapter_name!r} cannot route a ref requiring 'Feishu'"
        )
    bot_config = getattr(bot, "bot_config", None)
    is_lark = getattr(bot_config, "is_lark", None)
    if not isinstance(is_lark, bool):
        raise RefUnavailableError("cannot verify whether the Feishu Bot is a Lark Bot")
    if getattr(bot_config, "api_base", None) is not None:
        raise RefUnavailableError("custom Feishu/Lark api_base is not supported")

    product = _LARK_NAMESPACE if is_lark else _FEISHU_NAMESPACE
    if expected_is_lark is not None and is_lark is not expected_is_lark:
        expected_product = _LARK_NAMESPACE if expected_is_lark else _FEISHU_NAMESPACE
        raise ValueError(f"{product} bot cannot route a {expected_product} ref")
    return product


def _feishu_selector(
    expected_is_lark: bool,
    app_id: str | None,
) -> Callable[[Target, Bot], Awaitable[bool]]:
    async def selector(_: Target, candidate: Bot) -> bool:
        try:
            _validate_feishu_bot(candidate, expected_is_lark=expected_is_lark)
            return app_id is None or candidate.self_id == app_id
        except (AttributeError, TypeError, ValueError):
            return False

    return selector


def _resolve_feishu_target_route(
    ref: UserRef | SceneRef,
    bot: Bot | None,
) -> _TargetRoute | None:
    if ref.namespace == _FEISHU_NAMESPACE or ref.namespace.startswith(
        f"{_FEISHU_NAMESPACE}:"
    ):
        product, expected_is_lark = _FEISHU_NAMESPACE, False
    elif ref.namespace == _LARK_NAMESPACE or ref.namespace.startswith(
        f"{_LARK_NAMESPACE}:"
    ):
        product, expected_is_lark = _LARK_NAMESPACE, True
    else:
        return None

    if isinstance(ref, UserRef) or ref.type is SceneKind.PRIVATE:
        try:
            app_id = _parse_feishu_app_namespace(ref.namespace, product)
        except ValueError as error:
            raise ValueError(
                f"namespace {ref.namespace!r} is not a valid app-local {product} "
                "identity namespace"
            ) from error
        private = True
    elif ref.type is SceneKind.GROUP:
        if ref.namespace != product:
            raise ValueError(
                f"namespace {ref.namespace!r} is not a valid {product} group identity "
                "namespace"
            )
        app_id = None
        private = False
    else:
        raise ValueError(
            f"scene type {ref.type!r} is not a supported {product} send target"
        )

    selector_app_id = app_id
    if bot is not None:
        _validate_feishu_bot(bot, expected_is_lark=expected_is_lark)
        if app_id is not None and bot.self_id != app_id:
            raise ValueError(
                f"bot self_id {bot.self_id!r} cannot route a {product} ref for "
                f"AppID {app_id!r}"
            )
        selector_app_id = bot.self_id

    # Feishu 与 Lark 共用同一个 Adapter 与 Alconna scope，由 selector 严格区分产品区域。
    return _TargetRoute(
        adapter_name="Feishu",
        target_scope=_FEISHU_NAMESPACE,
        channel=False,
        private=private,
        selector=_feishu_selector(expected_is_lark, selector_app_id),
    )


def _resolve_feishu_event_facts(event: Event) -> _FeishuEventFacts:
    # 调用方已校验 Event 来自 Feishu Adapter，可选依赖此时必然可导入。
    event_module = import_module("nonebot.adapters.feishu.event")
    GroupMessageEvent = event_module.GroupMessageEvent
    PrivateMessageEvent = event_module.PrivateMessageEvent
    if type(event) not in (GroupMessageEvent, PrivateMessageEvent):
        raise RefUnavailableError(
            f"unsupported Feishu event for persistent identity: {type(event)!r}"
        )

    message_event = cast(Any, event)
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
    session: Session,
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


def _validate_feishu_context(
    app_id: str,
    session: Session,
    event_facts: _FeishuEventFacts | None,
    scene_type: SceneType,
) -> None:
    if event_facts is not None:
        _validate_feishu_event(app_id, session, event_facts, scene_type)
        return
    if (
        scene_type not in (SceneType.PRIVATE, SceneType.GROUP)
        or session.scene.parent is not None
        or (scene_type == SceneType.PRIVATE and session.scene.id != session.user.id)
    ):
        raise RefUnavailableError(
            "unsupported Feishu scene shape for persistent identity"
        )


def _build_feishu_identity_policy(
    bot: Bot,
    session: Session,
    event: Event | None,
) -> _IdentityPolicy:
    product = _validate_feishu_bot(bot)
    event_facts = _resolve_feishu_event_facts(event) if event is not None else None
    scene_type, _ = _resolve_scene_type(session.scene.type)
    app_id = bot.self_id
    _validate_feishu_context(app_id, session, event_facts, scene_type)

    def user_namespace() -> str:
        return _build_feishu_app_namespace(product, app_id)

    def scene_namespace() -> str:
        if scene_type == SceneType.PRIVATE:
            return _build_feishu_app_namespace(product, app_id)
        return product

    return _IdentityPolicy(user_namespace, scene_namespace)
