import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.adapters.telegram.event import Event as TelegramEvent
from nonebot.adapters.telegram.event import (
    ForumTopicEditedMessageEvent,
    ForumTopicMessageEvent,
    GroupMessageEvent,
)
from nonebot.exception import ActionFailed
from nonebot_plugin_uninfo import (
    Scene,
    SceneType,
    Session,
    SupportAdapter,
    SupportScope,
    User,
)
from nonebot_plugin_uninfo.adapters.telegram.main import fetcher

from nonebot_plugin_uniref import (
    RefUnavailableError,
    SceneKind,
    SceneRef,
    UserRef,
    get_parent_scene_ref,
    get_scene_ref,
    get_user_ref,
)
from nonebot_plugin_uniref._platforms.context import _get_ref_context

_SUPERGROUP_ID = -1001234567890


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
    event_type: type[Any],
    *,
    chat_id: int = _SUPERGROUP_ID,
    thread_id: int | None = None,
) -> Any:
    data: dict[str, Any] = {
        "message_id": 1,
        "date": 1,
        "text": "hello",
        "chat": {"id": chat_id, "type": "supergroup", "title": "group"},
        "from": {"id": 123, "is_bot": False, "first_name": "Alice"},
    }
    if thread_id is not None:
        data.update({"message_thread_id": thread_id, "is_topic_message": True})
    edited = event_type is ForumTopicEditedMessageEvent
    if edited:
        data["edit_date"] = 2
    event = TelegramEvent.parse_event(
        {
            "update_id": 1,
            "edited_message" if edited else "message": data,
        }
    )
    assert type(event) is event_type
    return event


def _fetch_session(bot: Any, event: Any) -> Session:
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def test_telegram_group_or_general_message_produces_chat_and_user_refs() -> None:
    bot = _bot()
    event = _event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert get_user_ref(bot, session, event) == UserRef("Telegram", "123")
    assert get_scene_ref(bot, session, event) == SceneRef(
        "Telegram",
        SceneKind.GROUP,
        str(_SUPERGROUP_ID),
    )


@pytest.mark.parametrize(
    "event_type",
    [ForumTopicMessageEvent, ForumTopicEditedMessageEvent],
)
def test_telegram_forum_topic_uses_chat_scoped_thread_id(
    event_type: type[Any],
) -> None:
    bot = _bot()
    event = _event(event_type, thread_id=7)
    session = _fetch_session(bot, event)

    assert session.scene.type == SceneType.CHANNEL_TEXT
    assert session.scene.id == "7"
    assert session.scene.parent is not None
    assert session.scene.parent.id == str(_SUPERGROUP_ID)
    assert get_scene_ref(bot, session, event) == SceneRef(
        f"Telegram:{_SUPERGROUP_ID}",
        SceneKind.CHANNEL_TEXT,
        "7",
    )
    refs = _get_ref_context(bot, session, event)
    assert refs.build_scene_ref("8") == SceneRef(
        f"Telegram:{_SUPERGROUP_ID}",
        SceneKind.CHANNEL_TEXT,
        "8",
    )
    assert get_parent_scene_ref(bot, session, event) == SceneRef(
        "Telegram",
        SceneKind.GUILD,
        str(_SUPERGROUP_ID),
    )


def test_telegram_topic_identity_includes_its_chat() -> None:
    bot = _bot()
    first_event = _event(ForumTopicMessageEvent, thread_id=7)
    second_event = _event(
        ForumTopicMessageEvent,
        chat_id=_SUPERGROUP_ID - 1,
        thread_id=7,
    )

    first = get_scene_ref(bot, _fetch_session(bot, first_event), first_event)
    second = get_scene_ref(bot, _fetch_session(bot, second_event), second_event)

    assert first.namespace == f"Telegram:{_SUPERGROUP_ID}"
    assert second.namespace == f"Telegram:{_SUPERGROUP_ID - 1}"
    assert first.id == second.id == "7"
    assert first != second


@pytest.mark.parametrize(
    "parent",
    [
        None,
        Scene(id=str(_SUPERGROUP_ID), type=SceneType.GROUP),
        Scene(
            id=str(_SUPERGROUP_ID),
            type=SceneType.GUILD,
            parent=Scene(id="-100999", type=SceneType.GUILD),
        ),
    ],
)
def test_telegram_topic_requires_a_direct_chat_parent(
    parent: Scene | None,
) -> None:
    bot = _bot()
    session = Session(
        self_id=bot.self_id,
        adapter=SupportAdapter.telegram,
        scope=SupportScope.telegram,
        user=User(id="123"),
        scene=Scene(id="7", type=SceneType.CHANNEL_TEXT, parent=parent),
    )

    with pytest.raises(RefUnavailableError, match="direct parent chat"):
        get_scene_ref(bot, session)
    if parent is not None:
        with pytest.raises(RefUnavailableError, match="direct parent chat"):
            get_parent_scene_ref(bot, session)


@pytest.mark.parametrize(
    ("scene_id", "scene_type", "error", "message"),
    [
        ("bad", SceneType.CHANNEL_TEXT, ValueError, "canonical decimal integer"),
        ("0", SceneType.CHANNEL_TEXT, ValueError, "positive canonical decimal integer"),
        ("7", 999, RefUnavailableError, "unsupported Uninfo scene type"),
    ],
)
def test_telegram_parent_scene_ref_validates_current_scene(
    scene_id: str,
    scene_type: Any,
    error: type[Exception],
    message: str,
) -> None:
    bot = _bot()
    session = Session(
        self_id=bot.self_id,
        adapter=SupportAdapter.telegram,
        scope=SupportScope.telegram,
        user=User(id="123"),
        scene=Scene(
            id=scene_id,
            type=scene_type,
            parent=Scene(id=str(_SUPERGROUP_ID), type=SceneType.GUILD),
        ),
    )

    with pytest.raises(error, match=message):
        get_scene_ref(bot, session)
    with pytest.raises(error, match=message):
        get_parent_scene_ref(bot, session)
