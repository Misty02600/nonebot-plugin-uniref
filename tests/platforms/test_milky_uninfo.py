import asyncio
from types import SimpleNamespace
from typing import Any

from nonebot.adapters.milky.event import FriendMessageEvent, GroupMessageEvent
from nonebot_plugin_uninfo.adapters.milky.main import fetcher

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)


def _bot(self_id: str = "10000") -> Any:
    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: "Milky"),
    )


def _fetch_session(bot: Any, event: FriendMessageEvent | GroupMessageEvent):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def _friend_event() -> FriendMessageEvent:
    return FriendMessageEvent.model_validate(
        {
            "time": 1,
            "self_id": 10000,
            "data": {
                "message_scene": "friend",
                "peer_id": 12345,
                "message_seq": 1,
                "sender_id": 12345,
                "time": 1,
                "segments": [],
                "friend": {
                    "user_id": 12345,
                    "nickname": "friend",
                    "sex": "unknown",
                    "qid": "",
                    "remark": "",
                    "category": {"category_id": 0, "category_name": "default"},
                },
            },
        }
    )


def _group_event() -> GroupMessageEvent:
    return GroupMessageEvent.model_validate(
        {
            "time": 1,
            "self_id": 10000,
            "data": {
                "message_scene": "group",
                "peer_id": 67890,
                "message_seq": 2,
                "sender_id": 12345,
                "time": 1,
                "segments": [],
                "group": {
                    "group_id": 67890,
                    "group_name": "group",
                    "member_count": 2,
                    "max_member_count": 200,
                },
                "group_member": {
                    "user_id": 12345,
                    "nickname": "member",
                    "sex": "unknown",
                    "group_id": 67890,
                    "card": "",
                    "title": "",
                    "level": 1,
                    "role": "member",
                    "join_time": 1,
                    "last_sent_time": 1,
                },
            },
        }
    )


def test_milky_friend_message_produces_qqclient_refs() -> None:
    bot = _bot()
    session = _fetch_session(bot, _friend_event())

    assert get_user_ref(bot, session) == UserRef(namespace="QQClient", id="12345")
    assert get_scene_ref(bot, session) == SceneRef(
        namespace="QQClient",
        type=SceneKind.PRIVATE,
        id="12345",
    )


def test_milky_group_message_produces_qqclient_refs() -> None:
    bot = _bot()
    session = _fetch_session(bot, _group_event())

    assert get_user_ref(bot, session) == UserRef(namespace="QQClient", id="12345")
    assert get_scene_ref(bot, session) == SceneRef(
        namespace="QQClient",
        type=SceneKind.GROUP,
        id="67890",
    )
