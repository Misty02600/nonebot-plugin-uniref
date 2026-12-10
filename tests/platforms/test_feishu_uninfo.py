import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.adapters.feishu.event import GroupMessageEvent, PrivateMessageEvent
from nonebot.exception import ActionFailed, SkippedException
from nonebot_plugin_uninfo import SceneType
from nonebot_plugin_uninfo.adapters.feishu.main import fetcher

from nonebot_plugin_uniref import (
    RefUnavailableError,
    SceneKind,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)
from nonebot_plugin_uniref._platforms.context import _get_ref_context
from nonebot_plugin_uniref.params import _event_ref_context


def _event(
    event_type: type[GroupMessageEvent] | type[PrivateMessageEvent],
    *,
    app_id: str = "cli_app_1",
    open_id: str = "ou_user_1",
    chat_id: str = "oc_chat_1",
) -> GroupMessageEvent | PrivateMessageEvent:
    chat_type = "group" if issubclass(event_type, GroupMessageEvent) else "p2p"
    return event_type.model_validate(
        {
            "schema": "2.0",
            "header": {
                "event_id": "evt-1",
                "event_type": "im.message.receive_v1",
                "create_time": "1720000000000",
                "token": "token",
                "app_id": app_id,
                "tenant_key": "tenant",
            },
            "event": {
                "sender": {
                    "sender_id": {
                        "union_id": "on_union_1",
                        "user_id": "user_1",
                        "open_id": open_id,
                    },
                    "sender_type": "user",
                    "tenant_key": "tenant",
                },
                "message": {
                    "message_id": "om_1",
                    "create_time": "1720000000000",
                    "chat_id": chat_id,
                    "chat_type": chat_type,
                    "message_type": "text",
                    "content": '{"text":"hello"}',
                },
            },
        }
    )


def _bot(app_id: str = "cli_app_1", *, is_lark: bool = False) -> Any:
    async def call_api(*args: Any, **kwargs: Any) -> Any:
        raise ActionFailed("Feishu")

    return SimpleNamespace(
        self_id=app_id,
        adapter=SimpleNamespace(get_name=lambda: "Feishu"),
        bot_config=SimpleNamespace(is_lark=is_lark),
        call_api=call_api,
    )


def _fetch_session(bot: Any, event: GroupMessageEvent | PrivateMessageEvent):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def test_feishu_group_event_uses_app_local_open_id_and_app_independent_chat_id() -> (
    None
):
    bot = _bot()
    event = _event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    assert session.scene.type == SceneType.GROUP
    user_ref = get_user_ref(bot, session, event)
    scene_ref = get_scene_ref(bot, session, event)
    assert user_ref == UserRef(
        namespace="Feishu:cli_app_1",
        id="ou_user_1",
    )
    assert scene_ref == SceneRef(
        namespace="Feishu",
        type=SceneKind.GROUP,
        id="oc_chat_1",
    )
    assert get_user_ref(bot, session) == user_ref
    assert get_scene_ref(bot, session) == scene_ref

    context = _get_ref_context(bot, session, event)
    assert context.build_user_ref("ou_mentioned") == UserRef(
        namespace="Feishu:cli_app_1",
        id="ou_mentioned",
    )
    assert context.build_scene_ref("oc_other") == SceneRef(
        namespace="Feishu",
        type=SceneKind.GROUP,
        id="oc_other",
    )


def test_feishu_private_event_uses_open_id_for_user_and_scene() -> None:
    app_id = "cli:app_1"
    bot = _bot(app_id)
    event = _event(PrivateMessageEvent, app_id=app_id)
    session = _fetch_session(bot, event)

    assert session is not None
    assert session.scene.type == SceneType.PRIVATE
    assert get_user_ref(bot, session, event) == UserRef(
        namespace="Feishu:cli:app_1",
        id="ou_user_1",
    )
    assert get_scene_ref(bot, session, event) == SceneRef(
        namespace="Feishu:cli:app_1",
        type=SceneKind.PRIVATE,
        id="ou_user_1",
    )


def test_feishu_event_app_id_must_match_bot() -> None:
    bot = _bot("cli_app_2")
    event = _event(GroupMessageEvent, app_id="cli_app_1")
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(ValueError, match="event AppID"):
        get_scene_ref(bot, session, event)


def test_lark_bot_is_rejected_before_creating_refs() -> None:
    bot = _bot(is_lark=True)
    event = _event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="Lark identity is not supported"):
        get_user_ref(bot, session, event)


def test_feishu_bot_without_product_flag_is_rejected() -> None:
    bot = _bot()
    del bot.bot_config
    event = _event(PrivateMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="cannot verify"):
        get_user_ref(bot, session, event)


def test_unsupported_feishu_event_skips_ref_context() -> None:
    class DerivedGroupMessageEvent(GroupMessageEvent):
        pass

    bot = _bot()
    event = _event(DerivedGroupMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="unsupported Feishu event"):
        get_user_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)
