import asyncio
from functools import lru_cache
from types import SimpleNamespace
from typing import Any

import nonebot
import pytest
from nonebot.adapters.discord import Adapter as DiscordAdapter
from nonebot.adapters.discord import Bot as DiscordBot
from nonebot.adapters.discord.config import BotInfo as DiscordBotInfo
from nonebot.adapters.feishu import Adapter as FeishuAdapter
from nonebot.adapters.feishu import Bot as FeishuBot
from nonebot.adapters.feishu.config import BotConfig as FeishuBotConfig
from nonebot.adapters.feishu.models import BotInfo as FeishuBotInfo
from nonebot.adapters.milky import Adapter as MilkyAdapter
from nonebot.adapters.milky import Bot as MilkyBot
from nonebot.adapters.milky.config import ClientInfo as MilkyClientInfo
from nonebot.adapters.onebot.v11 import Adapter as OneBotV11Adapter
from nonebot.adapters.onebot.v11 import Bot as OneBotV11Bot
from nonebot.adapters.qq import Adapter as QQAdapter
from nonebot.adapters.qq import Bot as QQBot
from nonebot.adapters.qq.config import BotInfo as QQBotInfo
from nonebot.adapters.telegram import Adapter as TelegramAdapter
from nonebot.adapters.telegram import Bot as TelegramBot
from nonebot.adapters.telegram.config import BotConfig as TelegramBotConfig
from nonebot.config import Env
from nonebot.drivers import ASGIMixin, HTTPClientMixin, WebSocketClientMixin
from nonebot.drivers.none import Driver as NoneDriver
from nonebot_plugin_alconna import SerializeFailed, UniMessage
from nonebot_plugin_alconna.uniseg.target import TARGET_RECORD

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    TargetUnavailableError,
    UserRef,
    ref_to_target,
)

_UNSET = object()


class _FullTestDriver(NoneDriver, ASGIMixin, HTTPClientMixin, WebSocketClientMixin):
    @property
    def server_app(self) -> Any:
        return None

    @property
    def asgi(self) -> Any:
        return None

    def setup_http_server(self, setup: Any) -> None:
        pass

    def setup_websocket_server(self, setup: Any) -> None:
        pass

    async def request(self, setup: Any) -> Any:
        raise NotImplementedError

    def stream_request(self, setup: Any, *, chunk_size: int = 1024) -> Any:
        raise NotImplementedError

    def get_session(self, *args: Any, **kwargs: Any) -> Any:
        raise NotImplementedError

    def websocket(self, setup: Any) -> Any:
        raise NotImplementedError


@lru_cache(maxsize=1)
def _test_driver() -> _FullTestDriver:
    base = nonebot.get_driver()
    return _FullTestDriver(Env(environment=base.env), base.config)


def _real_bots() -> dict[str, tuple[Any, Any]]:
    driver = _test_driver()
    ob11_adapter = OneBotV11Adapter(driver)
    milky_adapter = MilkyAdapter(driver)
    telegram_adapter = TelegramAdapter(driver)
    discord_adapter = DiscordAdapter(driver)
    qq_adapter = QQAdapter(driver)
    feishu_adapter = FeishuAdapter(driver)
    feishu_info = FeishuBotInfo.model_validate(
        {
            "activate_status": 2,
            "app_name": "bot",
            "avatar_url": "https://example.com/avatar.png",
            "ip_white_list": [],
            "open_id": "ou_bot",
        }
    )

    def make_feishu(app_id: str, *, is_lark: bool) -> FeishuBot:
        return FeishuBot(
            feishu_adapter,
            app_id,
            bot_config=FeishuBotConfig(
                app_id=app_id,
                app_secret="secret",
                verification_token="token",
                is_lark=is_lark,
            ),
            bot_info=feishu_info,
        )

    return {
        "onebot11": (
            OneBotV11Bot(ob11_adapter, "10001"),
            OneBotV11Bot(ob11_adapter, "10002"),
        ),
        "milky": (
            MilkyBot(milky_adapter, "10001", MilkyClientInfo()),
            MilkyBot(milky_adapter, "10002", MilkyClientInfo()),
        ),
        "telegram": (
            TelegramBot(
                telegram_adapter,
                "20001",
                config=TelegramBotConfig(token="20001:token"),
            ),
            TelegramBot(
                telegram_adapter,
                "20002",
                config=TelegramBotConfig(token="20002:token"),
            ),
        ),
        "discord": (
            DiscordBot(discord_adapter, "30001", DiscordBotInfo(token="token-1")),
            DiscordBot(discord_adapter, "30002", DiscordBotInfo(token="token-2")),
        ),
        "qq": (
            QQBot(
                qq_adapter,
                "app-1",
                QQBotInfo(id="app-1", token="token-1", secret="secret-1"),
            ),
            QQBot(
                qq_adapter,
                "app-2",
                QQBotInfo(id="app-2", token="token-2", secret="secret-2"),
            ),
        ),
        "feishu": (
            make_feishu("cli_app_1", is_lark=False),
            make_feishu("cli_app_2", is_lark=False),
        ),
        "lark": (
            make_feishu("cli_app_1", is_lark=True),
            make_feishu("cli_app_2", is_lark=True),
        ),
    }


def _bot(self_id: Any, adapter_name: str, *, platform: Any = _UNSET) -> Any:
    kwargs: dict[str, Any] = {
        "self_id": self_id,
        "adapter": SimpleNamespace(get_name=lambda: adapter_name),
    }
    if platform is not _UNSET:
        kwargs["platform"] = platform
    return SimpleNamespace(**kwargs)


@pytest.mark.parametrize(
    ("ref", "expected_adapter"),
    [
        (UserRef(namespace="QQClient", id="123"), None),
        (UserRef(namespace="Telegram", id="123"), "Telegram"),
        (UserRef(namespace="Discord", id="123"), "Discord"),
    ],
)
def test_user_ref_converts_to_private_target(
    ref: UserRef,
    expected_adapter: str | None,
) -> None:
    target = ref_to_target(ref)

    assert target.id == ref.id
    assert target.private is True
    assert target.channel is False
    assert target.adapter == expected_adapter
    assert target.scope == ref.namespace
    assert target.self_id is None


@pytest.mark.parametrize(
    ("ref", "channel", "private"),
    [
        (
            SceneRef(namespace="QQClient", type=SceneKind.PRIVATE, id="123"),
            False,
            True,
        ),
        (
            SceneRef(namespace="QQClient", type=SceneKind.GROUP, id="456"),
            False,
            False,
        ),
        (
            SceneRef(namespace="Telegram", type=SceneKind.PRIVATE, id="123"),
            False,
            True,
        ),
        (
            SceneRef(namespace="Telegram", type=SceneKind.GROUP, id="-456"),
            False,
            False,
        ),
        (
            SceneRef(namespace="Discord", type=SceneKind.PRIVATE, id="123"),
            False,
            True,
        ),
        (
            SceneRef(
                namespace="Discord",
                type=SceneKind.CHANNEL_TEXT,
                id="456",
            ),
            True,
            False,
        ),
    ],
)
def test_sendable_scene_ref_converts_to_target(
    ref: SceneRef,
    channel: bool,
    private: bool,
) -> None:
    target = ref_to_target(ref)

    assert target.id == ref.id
    assert target.channel is channel
    assert target.private is private


def test_explicit_bot_sets_platform_without_self_id() -> None:
    bot = _bot("bot-1", "Discord", platform="discord")
    target = ref_to_target(
        UserRef(namespace="Discord", id="123"),
        bot=bot,
    )

    assert target.self_id is None
    assert target.platform == ["discord"]
    assert target.selector is not None
    assert asyncio.run(target.selector(bot))
    assert not asyncio.run(
        target.selector(_bot("bot-2", "Discord", platform="discord"))
    )
    assert not asyncio.run(target.selector(_bot("bot-1", "Discord", platform="other")))

    for ignored_platform in (None, ""):
        plain_target = ref_to_target(
            UserRef(namespace="Discord", id="123"),
            bot=_bot("bot-1", "Discord", platform=ignored_platform),
        )
        assert plain_target.platform is None


@pytest.mark.parametrize("invalid_self_id", ["", None, 123])
@pytest.mark.parametrize(
    ("ref", "bot_factory"),
    [
        (UserRef("QQClient", "123"), lambda sid: _bot(sid, "OneBot V11")),
        (UserRef("Telegram", "123"), lambda sid: _bot(sid, "Telegram")),
        (
            SceneRef("Telegram:-1001234567890", SceneKind.CHANNEL_TEXT, "7"),
            lambda sid: _bot(sid, "Telegram"),
        ),
        (UserRef("Discord", "123"), lambda sid: _bot(sid, "Discord")),
        (UserRef("QQAPI:app-1:c2c", "user-1"), lambda sid: _bot(sid, "QQ")),
        (
            SceneRef("Feishu", SceneKind.GROUP, "oc_chat_1"),
            lambda sid: SimpleNamespace(
                self_id=sid,
                adapter=SimpleNamespace(get_name=lambda: "Feishu"),
                bot_config=SimpleNamespace(is_lark=False, api_base=None),
            ),
        ),
    ],
)
def test_ref_to_target_rejects_invalid_bot_self_id(
    invalid_self_id: Any,
    ref: UserRef | SceneRef,
    bot_factory: Any,
) -> None:
    with pytest.raises(TargetUnavailableError, match="Bot self_id"):
        ref_to_target(ref, bot=bot_factory(invalid_self_id))


@pytest.mark.parametrize(
    ("ref", "matching_keys", "first_only"),
    [
        (UserRef("QQClient", "123"), ("onebot11", "milky"), False),
        (
            SceneRef("QQClient", SceneKind.PRIVATE, "123"),
            ("onebot11", "milky"),
            False,
        ),
        (
            SceneRef("QQClient", SceneKind.GROUP, "456"),
            ("onebot11", "milky"),
            False,
        ),
        (UserRef("Telegram", "123"), ("telegram",), False),
        (SceneRef("Telegram", SceneKind.PRIVATE, "123"), ("telegram",), False),
        (SceneRef("Telegram", SceneKind.GROUP, "-456"), ("telegram",), False),
        (
            SceneRef("Telegram:-1001234567890", SceneKind.CHANNEL_TEXT, "7"),
            ("telegram",),
            False,
        ),
        (UserRef("Discord", "123"), ("discord",), False),
        (SceneRef("Discord", SceneKind.PRIVATE, "123"), ("discord",), False),
        (SceneRef("Discord", SceneKind.CHANNEL_TEXT, "456"), ("discord",), False),
        (UserRef("QQAPI:app-1:c2c", "user-1"), ("qq",), True),
        (UserRef("QQAPI:app-1:guild:guild-1", "user-1"), ("qq",), True),
        (SceneRef("QQAPI:app-1", SceneKind.PRIVATE, "user-1"), ("qq",), True),
        (SceneRef("QQAPI:app-1", SceneKind.GROUP, "group-1"), ("qq",), True),
        (
            SceneRef("QQAPI:app-1", SceneKind.CHANNEL_TEXT, "channel-1"),
            ("qq",),
            True,
        ),
        (UserRef("Feishu:cli_app_1", "ou_user_1"), ("feishu",), True),
        (
            SceneRef("Feishu:cli_app_1", SceneKind.PRIVATE, "ou_user_1"),
            ("feishu",),
            True,
        ),
        (SceneRef("Feishu", SceneKind.GROUP, "oc_chat_1"), ("feishu",), False),
        (UserRef("Lark:cli_app_1", "ou_user_1"), ("lark",), True),
        (
            SceneRef("Lark:cli_app_1", SceneKind.PRIVATE, "ou_user_1"),
            ("lark",),
            True,
        ),
        (SceneRef("Lark", SceneKind.GROUP, "oc_chat_1"), ("lark",), False),
    ],
)
def test_ref_to_target_selects_real_adapter_bots(
    ref: UserRef | SceneRef,
    matching_keys: tuple[str, ...],
    first_only: bool,
) -> None:
    bots = _real_bots()
    target = ref_to_target(ref)

    assert target.platform is None
    assert target.selector is not None
    dumped = target.dump()
    assert dumped["scope"] == target.scope
    assert "scope" not in dumped["extra"]

    for key, (primary_bot, secondary_bot) in bots.items():
        if key in matching_keys:
            assert asyncio.run(target.selector(primary_bot))
            assert asyncio.run(target.selector(secondary_bot)) is (not first_only)
        else:
            assert not asyncio.run(target.selector(primary_bot))
            assert not asyncio.run(target.selector(secondary_bot))

    for key in matching_keys:
        primary_bot, secondary_bot = bots[key]
        bound_target = ref_to_target(ref, bot=primary_bot)
        assert bound_target.platform is None
        assert bound_target.self_id is None
        assert bound_target.selector is not None
        assert asyncio.run(bound_target.selector(primary_bot))
        assert not asyncio.run(bound_target.selector(secondary_bot))
        for other_key, (other_primary, _) in bots.items():
            if other_key != key:
                assert not asyncio.run(bound_target.selector(other_primary))


def test_discord_dm_bypasses_target_cache_while_channel_and_telegram_keep_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bots = _real_bots()
    discord_bot, _ = bots["discord"]
    telegram_bot, _ = bots["telegram"]
    discord_cache_calls: list[str] = []
    telegram_cache_calls: list[str] = []

    async def discord_cache(target: Any) -> bool:
        discord_cache_calls.append(target.id)
        return bool(target.channel and target.id == "456")

    async def telegram_cache(target: Any) -> bool:
        telegram_cache_calls.append(target.id)
        return target.id in {"123", "-456", "-1001234567890"}

    monkeypatch.setitem(TARGET_RECORD, discord_bot.self_id, discord_cache)
    monkeypatch.setitem(TARGET_RECORD, telegram_bot.self_id, telegram_cache)

    for dm_ref in (
        UserRef("Discord", "123"),
        SceneRef("Discord", SceneKind.PRIVATE, "123"),
    ):
        dm_target = ref_to_target(dm_ref)
        assert dm_target.selector is not None
        assert asyncio.run(dm_target.selector(discord_bot))
        assert not asyncio.run(dm_target.selector(telegram_bot))
        assert dm_target.self_id is None
    assert discord_cache_calls == []

    cached_channel = ref_to_target(SceneRef("Discord", SceneKind.CHANNEL_TEXT, "456"))
    uncached_channel = ref_to_target(SceneRef("Discord", SceneKind.CHANNEL_TEXT, "789"))
    assert cached_channel.selector is not None
    assert uncached_channel.selector is not None
    assert asyncio.run(cached_channel.selector(discord_bot))
    assert not asyncio.run(uncached_channel.selector(discord_bot))
    assert discord_cache_calls == ["456", "789"]

    for tg_ref, expected in (
        (UserRef("Telegram", "123"), True),
        (SceneRef("Telegram", SceneKind.GROUP, "-456"), True),
        (SceneRef("Telegram:-1001234567890", SceneKind.CHANNEL_TEXT, "7"), True),
        (UserRef("Telegram", "999"), False),
    ):
        tg_target = ref_to_target(tg_ref)
        assert tg_target.selector is not None
        assert asyncio.run(tg_target.selector(telegram_bot)) is expected
    assert telegram_cache_calls == ["123", "-456", "-1001234567890", "999"]


def test_mismatched_bot_is_rejected() -> None:
    with pytest.raises(TargetUnavailableError, match="cannot route"):
        ref_to_target(
            UserRef(namespace="Telegram", id="123"),
            bot=_bot("bot-1", "Discord"),
        )


@pytest.mark.parametrize(
    "ref",
    [
        UserRef("QQClient", "123:456"),
        SceneRef("QQClient", SceneKind.GROUP, "group"),
        UserRef("Telegram", "0"),
        SceneRef("Telegram", SceneKind.GROUP, "123"),
        SceneRef("Telegram", SceneKind.GROUP, "+123"),
        UserRef("Discord", "00123"),
        SceneRef("Discord", SceneKind.CHANNEL_TEXT, "-1"),
    ],
)
def test_ref_to_target_rejects_invalid_known_platform_ids(
    ref: UserRef | SceneRef,
) -> None:
    with pytest.raises(TargetUnavailableError, match="canonical decimal integer"):
        ref_to_target(ref)


@pytest.mark.parametrize("adapter_name", ["OneBot V11", "Milky"])
def test_qqclient_target_accepts_verified_runtime_adapters(
    adapter_name: str,
) -> None:
    target = ref_to_target(
        SceneRef(namespace="QQClient", type=SceneKind.GROUP, id="456"),
        bot=_bot("bot-1", adapter_name),
    )

    assert target.scope == "QQClient"
    assert target.adapter is None
    assert target.self_id is None
    assert target.selector is not None
    assert asyncio.run(target.selector(_bot("bot-1", adapter_name)))
    assert not asyncio.run(target.selector(_bot("bot-2", adapter_name)))
    other_adapter = "Milky" if adapter_name == "OneBot V11" else "OneBot V11"
    assert not asyncio.run(target.selector(_bot("bot-1", other_adapter)))


@pytest.mark.parametrize("adapter_name", ["Kritor", "Mirai"])
def test_qqclient_target_rejects_unverified_explicit_bot(
    adapter_name: str,
) -> None:
    with pytest.raises(TargetUnavailableError, match="cannot route"):
        ref_to_target(
            UserRef(namespace="QQClient", id="123"),
            bot=_bot("bot-1", adapter_name),
        )


@pytest.mark.parametrize(
    ("adapter_name", "expected"),
    [
        ("OneBot V11", True),
        ("Milky", True),
        ("Kritor", False),
        ("Mirai", False),
        ("Discord", False),
    ],
)
def test_qqclient_target_only_selects_verified_adapters(
    adapter_name: str,
    expected: bool,
) -> None:
    target = ref_to_target(UserRef(namespace="QQClient", id="123"))

    assert target.selector is not None
    assert asyncio.run(target.selector(_bot("bot-1", adapter_name))) is expected


@pytest.mark.parametrize(
    "ref",
    [
        SceneRef(namespace="QQClient", type=SceneKind.CHANNEL_TEXT, id="456"),
        SceneRef(namespace="Discord", type=SceneKind.GUILD, id="456"),
    ],
)
def test_unsupported_target_shape_is_rejected(
    ref: UserRef | SceneRef,
) -> None:
    with pytest.raises(TargetUnavailableError):
        ref_to_target(ref)


def test_ref_to_target_rejects_unknown_ref_type() -> None:
    with pytest.raises(TypeError, match="unsupported ref"):
        ref_to_target(object())  # type: ignore[arg-type]


def test_target_unavailable_error_is_a_serialize_failure() -> None:
    with pytest.raises(SerializeFailed) as exc_info:
        ref_to_target(SceneRef("Discord", SceneKind.GUILD, "456"))

    assert isinstance(exc_info.value, TargetUnavailableError)


def test_strict_target_without_online_bot_fails_through_normal_send() -> None:
    target = ref_to_target(
        UserRef("Telegram", "123"),
        bot=_bot("bot-1", "Telegram"),
    )

    with pytest.raises(SerializeFailed):
        asyncio.run(UniMessage("test").send(target=target))
