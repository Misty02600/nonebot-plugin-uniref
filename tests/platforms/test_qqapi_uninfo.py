import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.adapters.qq.event import (
    AtMessageCreateEvent,
    C2CMessageCreateEvent,
    ChannelCreateEvent,
    DirectMessageCreateEvent,
    GroupAtMessageCreateEvent,
    GroupMessageCreateEvent,
    InteractionCreateEvent,
    MessageCreateEvent,
)
from nonebot.exception import ActionFailed, SkippedException
from nonebot_plugin_uninfo import SceneType
from nonebot_plugin_uninfo.adapters.qq.main import fetcher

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
from nonebot_plugin_uniref.params import _event_ref_context


def _bot(
    app_id: str,
    *,
    channel_type: int = 0,
    lookup_fails: bool = False,
) -> Any:
    async def get_guild(*, guild_id: str) -> Any:
        if lookup_fails:
            raise ActionFailed("QQ")
        return SimpleNamespace(id=guild_id, name="guild", icon="guild-icon")

    async def get_channel(*, channel_id: str) -> Any:
        if lookup_fails:
            raise ActionFailed("QQ")
        return SimpleNamespace(
            id=channel_id,
            guild_id="guild-1",
            name="channel",
            type=channel_type,
        )

    async def get_member(*, guild_id: str, user_id: str) -> Any:
        if lookup_fails:
            raise ActionFailed("QQ")
        return SimpleNamespace(
            user=SimpleNamespace(
                id=user_id,
                username="member",
                avatar="member-avatar",
            ),
            nick="member",
            roles=[],
            joined_at=None,
        )

    return SimpleNamespace(
        self_id=app_id,
        bot_info=SimpleNamespace(id=app_id),
        self_info=SimpleNamespace(
            id=f"bot-user-{app_id}",
            username="bot",
            avatar="bot-avatar",
        ),
        adapter=SimpleNamespace(get_name=lambda: "QQ"),
        get_guild=get_guild,
        get_channel=get_channel,
        get_member=get_member,
    )


def _fetch_session(bot: Any, event: Any):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def _c2c_event(message_id: str, user_openid: str) -> C2CMessageCreateEvent:
    return C2CMessageCreateEvent.model_validate(
        {
            "id": message_id,
            "content": "hello",
            "timestamp": "2026-08-21T00:00:00+08:00",
            "author": {
                "id": "different-raw-author-id",
                "user_openid": user_openid,
                "union_openid": "discarded-union-openid",
                "username": "user",
            },
        }
    )


def _group_event(
    message_id: str,
    event_type: type[GroupMessageCreateEvent] = GroupMessageCreateEvent,
) -> GroupMessageCreateEvent:
    return event_type.model_validate(
        {
            "id": message_id,
            "content": "hello",
            "timestamp": "2026-08-21T00:00:00+08:00",
            "author": {
                "id": "different-raw-author-id",
                "bot": False,
                "member_openid": "member-openid",
                "member_role": "member",
                "union_openid": "discarded-union-openid",
                "username": "member",
            },
            "group_id": "raw-group-id",
            "group_openid": "group-openid",
        }
    )


def _channel_event(
    event_type: type[MessageCreateEvent] | type[AtMessageCreateEvent],
    message_id: str,
    *,
    channel_id: str = "channel-1",
    guild_id: str = "guild-1",
    user_id: str = "guild-user-1",
) -> MessageCreateEvent | AtMessageCreateEvent:
    return event_type.model_validate(
        {
            "id": message_id,
            "channel_id": channel_id,
            "guild_id": guild_id,
            "content": "hello",
            "timestamp": "2026-08-22T00:00:00+08:00",
            "author": {
                "id": user_id,
                "username": "user",
                "avatar": "https://example.invalid/avatar.png",
                "bot": False,
            },
        }
    )


def test_qq_c2c_real_event_produces_app_qualified_refs() -> None:
    bot = _bot("app-1")
    event = _c2c_event("message-1", "user-openid")

    session = _fetch_session(bot, event)

    expected_user = UserRef(
        namespace="QQAPI:app-1:c2c",
        id="user-openid",
    )
    expected_scene = SceneRef(
        namespace="QQAPI:app-1",
        type=SceneKind.PRIVATE,
        id="user-openid",
    )
    for event_arg in (None, event):
        assert get_user_ref(bot, session, event_arg) == expected_user
        assert get_scene_ref(bot, session, event_arg) == expected_scene


@pytest.mark.parametrize(
    "event_type",
    [GroupMessageCreateEvent, GroupAtMessageCreateEvent],
)
def test_qq_group_real_event_produces_group_local_member_and_scene_refs(
    event_type: type[GroupMessageCreateEvent],
) -> None:
    bot = _bot("app-1")
    event = _group_event("message-2", event_type)

    session = _fetch_session(bot, event)

    expected_user = UserRef(
        namespace="QQAPI:app-1:group:group-openid",
        id="member-openid",
    )
    expected_scene = SceneRef(
        namespace="QQAPI:app-1",
        type=SceneKind.GROUP,
        id="group-openid",
    )
    for event_arg in (None, event):
        assert get_user_ref(bot, session, event_arg) == expected_user
        assert get_scene_ref(bot, session, event_arg) == expected_scene


@pytest.mark.parametrize("event_type", [MessageCreateEvent, AtMessageCreateEvent])
def test_qq_channel_message_produces_guild_user_and_app_scene_refs(
    event_type: type[MessageCreateEvent] | type[AtMessageCreateEvent],
) -> None:
    bot = _bot("app-1")
    event = _channel_event(event_type, "message-1")

    session = _fetch_session(bot, event)

    assert session.scene.parent is not None
    assert session.scene.parent.id == "guild-1"
    assert get_user_ref(bot, session, event) == UserRef(
        namespace="QQAPI:app-1:guild:guild-1",
        id="guild-user-1",
    )
    assert _get_ref_context(bot, session, event).build_user_ref(
        "mentioned-user"
    ) == UserRef(
        namespace="QQAPI:app-1:guild:guild-1",
        id="mentioned-user",
    )
    assert get_parent_scene_ref(bot, session, event) == SceneRef(
        namespace="QQAPI:app-1",
        type=SceneKind.GUILD,
        id="guild-1",
    )
    scene_ref = get_scene_ref(bot, session, event)
    assert scene_ref == SceneRef(
        namespace="QQAPI:app-1",
        type=SceneKind.CHANNEL_TEXT,
        id="channel-1",
    )
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_scene_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_user_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_parent_scene_ref(bot, session)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session)


def test_qq_channel_user_identity_is_shared_by_subchannels_but_not_guilds() -> None:
    def user_ref(app_id: str, channel_id: str, guild_id: str) -> UserRef:
        bot = _bot(app_id)
        event = _channel_event(
            MessageCreateEvent,
            f"message-{channel_id}",
            channel_id=channel_id,
            guild_id=guild_id,
        )
        return get_user_ref(bot, _fetch_session(bot, event), event)

    first = user_ref("app-1", "channel-1", "guild-1")
    assert first == user_ref("app-1", "channel-2", "guild-1")
    assert first != user_ref("app-1", "channel-1", "guild-2")
    assert first != user_ref("app-2", "channel-1", "guild-1")


def test_qq_channel_message_subclass_is_not_implicitly_supported() -> None:
    class DerivedMessageCreateEvent(MessageCreateEvent):
        pass

    bot = _bot("app-1")
    event = _channel_event(DerivedMessageCreateEvent, "message-1")

    session = _fetch_session(bot, event)

    with pytest.raises(RefUnavailableError, match="unsupported QQAPI event"):
        get_scene_ref(bot, session, event)
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI event"):
        get_parent_scene_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)


@pytest.mark.parametrize(
    ("channel_type", "lookup_fails"),
    [(0, True), (99999, False)],
    ids=["metadata-lookup-fails", "unknown-channel-type"],
)
def test_qq_channel_message_uses_event_type_when_uninfo_falls_back(
    channel_type: int,
    lookup_fails: bool,
) -> None:
    bot = _bot(
        "app-1",
        channel_type=channel_type,
        lookup_fails=lookup_fails,
    )
    event = _channel_event(MessageCreateEvent, "message-1")

    session = _fetch_session(bot, event)

    assert session.scene.type == SceneType.CHANNEL_TEXT
    assert get_scene_ref(bot, session, event) == SceneRef(
        namespace="QQAPI:app-1",
        type=SceneKind.CHANNEL_TEXT,
        id="channel-1",
    )


def test_qq_channel_message_rejects_non_text_session_type() -> None:
    bot = _bot("app-1", channel_type=2)
    event = _channel_event(MessageCreateEvent, "message-1")

    session = _fetch_session(bot, event)

    with pytest.raises(ValueError, match="event facts do not match"):
        get_scene_ref(bot, session, event)


def test_qq_channel_direct_message_remains_rejected() -> None:
    bot = _bot("app-1")
    event = DirectMessageCreateEvent.model_validate(
        {
            "id": "message-1",
            "channel_id": "dm-channel-1",
            "guild_id": "source-guild-1",
            "content": "hello",
            "timestamp": "2026-08-22T00:00:00+08:00",
            "author": {
                "id": "guild-user-1",
                "username": "user",
            },
        }
    )

    session = _fetch_session(bot, event)

    assert session.scene.type == SceneType.PRIVATE
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI event"):
        get_scene_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)


def test_qq_channel_lifecycle_event_remains_rejected() -> None:
    bot = _bot("app-1")
    event = ChannelCreateEvent.model_validate(
        {
            "id": "channel-1",
            "guild_id": "guild-1",
            "name": "channel",
            "type": 10005,
            "sub_type": 0,
            "position": 0,
            "op_user_id": "operator-1",
        }
    )

    session = _fetch_session(bot, event)

    assert session.scene.type == SceneType.CHANNEL_TEXT
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI event"):
        get_scene_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)


@pytest.mark.parametrize(
    ("chat_type", "event_fields", "expected_user", "expected_scene"),
    [
        (
            2,
            {"user_openid": "user-openid"},
            UserRef(namespace="QQAPI:app-1:c2c", id="user-openid"),
            SceneRef(
                namespace="QQAPI:app-1",
                type=SceneKind.PRIVATE,
                id="user-openid",
            ),
        ),
        (
            1,
            {
                "group_openid": "group-openid",
                "group_member_openid": "member-openid",
            },
            UserRef(namespace="QQAPI:app-1:group:group-openid", id="member-openid"),
            SceneRef(
                namespace="QQAPI:app-1",
                type=SceneKind.GROUP,
                id="group-openid",
            ),
        ),
        (
            0,
            {
                "scene": "guild",
                "guild_id": "guild-1",
                "channel_id": "channel-1",
                "data": {"resolved": {"user_id": "guild-user-1"}},
            },
            UserRef(namespace="QQAPI:app-1:guild:guild-1", id="guild-user-1"),
            SceneRef(
                namespace="QQAPI:app-1",
                type=SceneKind.CHANNEL_TEXT,
                id="channel-1",
            ),
        ),
    ],
)
def test_qq_interaction_real_event_uses_same_verified_domains(
    chat_type: int,
    event_fields: dict[str, Any],
    expected_user: UserRef,
    expected_scene: SceneRef,
) -> None:
    bot = _bot("app-1")
    event_data: dict[str, Any] = {
        "id": "interaction-1",
        "type": 11,
        "version": 1,
        "timestamp": "2026-08-21T00:00:00+08:00",
        "scene": "button",
        "chat_type": chat_type,
        "application_id": "app-1",
        "data": {"resolved": {}},
    }
    event_data.update(event_fields)
    event = InteractionCreateEvent.model_validate(event_data)

    session = _fetch_session(bot, event)

    assert session.user.id == expected_user.id
    assert get_user_ref(bot, session, event) == expected_user
    assert get_scene_ref(bot, session, event) == expected_scene


def test_qq_interaction_rejects_mismatched_application_id() -> None:
    bot = _bot("app-1")
    event = InteractionCreateEvent.model_validate(
        {
            "id": "interaction-1",
            "type": 11,
            "version": 1,
            "timestamp": "2026-08-21T00:00:00+08:00",
            "scene": "button",
            "chat_type": 2,
            "user_openid": "user-openid",
            "application_id": "another-app",
            "data": {"resolved": {}},
        }
    )
    session = _fetch_session(bot, event)

    with pytest.raises(ValueError, match="application_id"):
        get_scene_ref(bot, session, event)
    with pytest.raises(ValueError, match="application_id"):
        get_parent_scene_ref(bot, session, event)
    with pytest.raises(ValueError, match="application_id"):
        _event_ref_context(bot, session, event)


def test_qq_parent_scene_ref_rejects_conflicting_event_without_parent() -> None:
    bot = _bot("app-1")
    c2c_session = _fetch_session(bot, _c2c_event("message-1", "user-openid"))
    channel_event = _channel_event(MessageCreateEvent, "message-2")

    assert c2c_session.scene.parent is None
    with pytest.raises(ValueError, match="event facts do not match"):
        get_parent_scene_ref(bot, c2c_session, channel_event)
    with pytest.raises(ValueError, match="event facts do not match"):
        _event_ref_context(bot, c2c_session, channel_event)


@pytest.mark.parametrize(
    ("chat_type", "scene", "message"),
    [
        (0, "c2c", "unsupported QQAPI channel interaction scene"),
        (99, "button", "unsupported QQAPI interaction chat_type"),
    ],
)
def test_qq_interaction_rejects_unsupported_scene_or_chat_type(
    chat_type: int,
    scene: str,
    message: str,
) -> None:
    bot = _bot("app-1")
    event = InteractionCreateEvent.model_validate(
        {
            "id": "interaction-1",
            "type": 11,
            "version": 1,
            "timestamp": "2026-08-21T00:00:00+08:00",
            "scene": scene,
            "chat_type": chat_type,
            "guild_id": "guild-1",
            "channel_id": "channel-1",
            "application_id": "app-1",
            "data": {"resolved": {"user_id": "guild-user-1"}},
        }
    )
    session = _fetch_session(bot, event)

    with pytest.raises(RefUnavailableError, match=message):
        get_user_ref(bot, session, event)
    with pytest.raises(RefUnavailableError, match=message):
        get_scene_ref(bot, session, event)
    with pytest.raises(RefUnavailableError, match=message):
        get_parent_scene_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)
