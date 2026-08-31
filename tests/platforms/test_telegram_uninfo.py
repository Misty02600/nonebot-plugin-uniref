import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.adapters.telegram.event import ForumTopicMessageEvent, GroupMessageEvent
from nonebot.exception import ActionFailed
from nonebot_plugin_uninfo.adapters.telegram.main import fetcher

from nonebot_plugin_uniref import (
    RefUnavailableError,
    SceneKind,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)


def _bot(self_id: str = "999") -> Any:
    async def unavailable(**kwargs: Any) -> Any:
        raise ActionFailed("Telegram")

    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: "Telegram"),
        get_chat_member=unavailable,
        get_user_profile_photos=unavailable,
    )


def _event(
    event_type: type[GroupMessageEvent] | type[ForumTopicMessageEvent],
) -> GroupMessageEvent | ForumTopicMessageEvent:
    data: dict[str, Any] = {
        "message_id": 1,
        "date": 1,
        "chat": {"id": -1001, "type": "supergroup", "title": "group"},
        "from": {"id": 123, "is_bot": False, "first_name": "Alice"},
    }
    if event_type is ForumTopicMessageEvent:
        data.update({"message_thread_id": 7, "is_topic_message": True})
    return event_type.model_validate(data)


def _fetch_session(bot: Any, event: GroupMessageEvent | ForumTopicMessageEvent):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def test_telegram_group_message_produces_chat_and_user_refs() -> None:
    bot = _bot()
    event = _event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert get_user_ref(bot, session, event) == UserRef(namespace="Telegram", id="123")
    assert get_scene_ref(bot, session, event) == SceneRef(
        namespace="Telegram",
        type=SceneKind.GROUP,
        id="-1001",
    )


def test_telegram_forum_topic_remains_rejected() -> None:
    bot = _bot()
    event = _event(ForumTopicMessageEvent)
    session = _fetch_session(bot, event)

    with pytest.raises(RefUnavailableError, match="Telegram topic"):
        get_scene_ref(bot, session, event)
