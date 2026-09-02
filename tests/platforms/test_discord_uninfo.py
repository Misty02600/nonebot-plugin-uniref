import asyncio
from types import SimpleNamespace
from typing import Any

from nonebot.adapters.discord.event import (
    DirectMessageCreateEvent,
    GuildCreateEvent,
    GuildMessageCreateEvent,
)
from nonebot_plugin_uninfo.adapters.discord.main import fetcher

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)
from nonebot_plugin_uniref._platforms.context import _get_ref_context


def _bot(self_id: str = "999") -> Any:
    async def get_current_user() -> Any:
        return SimpleNamespace(id=999, username="bot", avatar=None)

    async def get_guild(*, guild_id: int) -> Any:
        return SimpleNamespace(id=guild_id, name="guild", icon=None)

    async def get_channel(*, channel_id: int) -> Any:
        return SimpleNamespace(id=channel_id, name="channel", type=0, icon=None)

    async def get_guild_member(**kwargs: Any) -> Any:
        return SimpleNamespace(nick="member", roles=[], joined_at=None)

    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: "Discord"),
        get_current_user=get_current_user,
        get_guild=get_guild,
        get_channel=get_channel,
        get_guild_member=get_guild_member,
    )


def _message_event(
    event_type: type[DirectMessageCreateEvent] | type[GuildMessageCreateEvent],
    *,
    guild_id: str | None = None,
) -> DirectMessageCreateEvent | GuildMessageCreateEvent:
    data: dict[str, Any] = {
        "id": "100",
        "channel_id": "200",
        "author": {
            "id": "300",
            "username": "alice",
            "discriminator": "0001",
            "avatar": None,
        },
        "content": "hello",
        "timestamp": "2026-08-31T00:00:00+00:00",
        "edited_timestamp": None,
        "tts": False,
        "mention_everyone": False,
        "mentions": [],
        "mention_roles": [],
        "attachments": [],
        "embeds": [],
        "pinned": False,
        "type": 0,
    }
    if guild_id is not None:
        data["guild_id"] = guild_id
    return event_type.model_validate(data)


def _fetch_session(
    bot: Any,
    event: DirectMessageCreateEvent | GuildCreateEvent | GuildMessageCreateEvent,
):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


def test_discord_private_and_guild_events_use_snowflake_refs() -> None:
    bot = _bot()
    private_event = _message_event(DirectMessageCreateEvent)
    private_session = _fetch_session(bot, private_event)
    guild_event = GuildCreateEvent.model_validate(
        {"id": "400", "name": "guild", "icon": None}
    )
    guild_session = _fetch_session(
        bot,
        guild_event,
    )

    assert get_user_ref(bot, private_session, private_event) == UserRef(
        namespace="Discord",
        id="300",
    )
    assert get_scene_ref(bot, private_session, private_event) == SceneRef(
        namespace="Discord",
        type=SceneKind.PRIVATE,
        id="300",
    )
    assert get_scene_ref(bot, guild_session, guild_event) == SceneRef(
        namespace="Discord",
        type=SceneKind.GUILD,
        id="400",
    )


def test_discord_channel_ref_does_not_depend_on_guild_parent() -> None:
    bot = _bot()

    def scene_ref(guild_id: str) -> SceneRef:
        event = _message_event(GuildMessageCreateEvent, guild_id=guild_id)
        return get_scene_ref(bot, _fetch_session(bot, event), event)

    assert (
        scene_ref("400")
        == scene_ref("401")
        == SceneRef(
            namespace="Discord",
            type=SceneKind.CHANNEL_TEXT,
            id="200",
        )
    )

    event = _message_event(GuildMessageCreateEvent, guild_id="400")
    session = _fetch_session(bot, event)
    assert _get_ref_context(bot, session, event).parent_scene_ref == SceneRef(
        namespace="Discord",
        type=SceneKind.GUILD,
        id="400",
    )
