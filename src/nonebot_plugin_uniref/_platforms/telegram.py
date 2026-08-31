from __future__ import annotations

from typing import TYPE_CHECKING

from nonebot_plugin_uninfo import SceneType, Session

from ..exceptions import RefUnavailableError
from ..refs import SceneKind, SceneRef, UserRef
from ._types import _parse_canonical_integer, _TargetRoute, _validate_value

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target

_TELEGRAM_NAMESPACE = "Telegram"


def _build_telegram_topic_id(chat_id: str, thread_id: str) -> str:
    chat = _parse_canonical_integer(chat_id, "Telegram topic chat_id", positive=False)
    thread = _parse_telegram_thread_id(thread_id)
    return f"{chat}:{thread}"


def _parse_telegram_topic_id(value: str) -> tuple[str, int]:
    value = _validate_value(value, "Telegram topic SceneRef id")
    chat_id, separator, thread_id = value.partition(":")
    if not separator or ":" in thread_id:
        raise ValueError(
            "Telegram topic SceneRef id must be '<chat_id>:<message_thread_id>'"
        )
    chat = _parse_canonical_integer(
        chat_id,
        "Telegram topic chat_id",
        positive=False,
    )
    return str(chat), _parse_telegram_thread_id(thread_id)


def _parse_telegram_thread_id(value: str) -> int:
    return _parse_canonical_integer(
        value,
        "Telegram message_thread_id",
        positive=True,
    )


def _resolve_telegram_scene_identity(
    session: Session,
    scene_type: SceneType,
    scene_id: str,
) -> tuple[str, str]:
    if scene_type != SceneType.CHANNEL_TEXT:
        return _TELEGRAM_NAMESPACE, scene_id

    parent = session.scene.parent
    if parent is None or parent.type != SceneType.GUILD or parent.parent is not None:
        raise RefUnavailableError(
            "Telegram topic identity requires a direct parent chat"
        )
    return _TELEGRAM_NAMESPACE, _build_telegram_topic_id(parent.id, scene_id)


def _telegram_selector(
    self_id: str | None,
) -> Callable[[Target, Bot], Awaitable[bool]]:
    async def selector(_: Target, candidate: Bot) -> bool:
        return candidate.adapter.get_name() == "Telegram" and (
            self_id is None or candidate.self_id == self_id
        )

    return selector


def _resolve_telegram_target_route(
    ref: UserRef | SceneRef,
    bot: Bot | None,
) -> _TargetRoute | None:
    if (
        not isinstance(ref, SceneRef)
        or ref.namespace != _TELEGRAM_NAMESPACE
        or ref.type is not SceneKind.CHANNEL_TEXT
    ):
        return None

    chat_id, thread_id = _parse_telegram_topic_id(ref.id)
    if bot is not None:
        actual_adapter = bot.adapter.get_name()
        if actual_adapter != "Telegram":
            raise ValueError(
                f"bot adapter {actual_adapter!r} cannot route a ref requiring "
                "'Telegram'"
            )

    return _TargetRoute(
        adapter_name="Telegram",
        target_scope=_TELEGRAM_NAMESPACE,
        channel=False,
        private=int(chat_id) > 0,
        selector=_telegram_selector(bot.self_id if bot is not None else None),
        target_id=chat_id,
        extra={"message_thread_id": thread_id},
    )
