import asyncio
from types import SimpleNamespace
from typing import Any

from nonebot.adapters.onebot.v11.event import GroupMessageEvent, PrivateMessageEvent
from nonebot.exception import ActionFailed
from nonebot_plugin_uninfo.adapters.onebot11.main import fetcher

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)


def _bot(self_id: str = "10000") -> Any:
    async def unavailable(**kwargs: Any) -> Any:
        raise ActionFailed("OneBot V11")

    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: "OneBot V11"),
        get_group_info=unavailable,
        get_group_member_info=unavailable,
    )


def _fetch_session(bot: Any, event: PrivateMessageEvent | GroupMessageEvent):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def _message_event(
    event_type: type[PrivateMessageEvent] | type[GroupMessageEvent],
) -> PrivateMessageEvent | GroupMessageEvent:
    is_group = event_type is GroupMessageEvent
    data: dict[str, Any] = {
        "time": 1,
        "self_id": 10000,
        "post_type": "message",
        "sub_type": "normal" if is_group else "friend",
        "user_id": 12345,
        "message_type": "group" if is_group else "private",
        "message_id": 1,
        "message": [],
        "original_message": [],
        "raw_message": "",
        "font": 0,
        "sender": {
            "user_id": 12345,
            "nickname": "user",
            "sex": "unknown",
            "age": 0,
            "card": "member" if is_group else "",
        },
    }
    if is_group:
        data["group_id"] = 67890
        data["sender"].update({"role": "member", "title": "", "level": ""})
    return event_type.model_validate(data)


def test_onebot11_private_message_produces_qqclient_refs() -> None:
    bot = _bot()
    event = _message_event(PrivateMessageEvent)
    session = _fetch_session(bot, event)

    assert get_user_ref(bot, session, event) == UserRef(
        namespace="QQClient", id="12345"
    )
    assert get_scene_ref(bot, session, event) == SceneRef(
        namespace="QQClient",
        type=SceneKind.PRIVATE,
        id="12345",
    )


def test_onebot11_group_message_matches_milky_qq_identity() -> None:
    bot = _bot()
    event = _message_event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert get_user_ref(bot, session, event) == UserRef(
        namespace="QQClient", id="12345"
    )
    assert get_scene_ref(bot, session, event) == SceneRef(
        namespace="QQClient",
        type=SceneKind.GROUP,
        id="67890",
    )
