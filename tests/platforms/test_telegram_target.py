import asyncio
from types import SimpleNamespace
from typing import Any

import nonebot
import pytest
from nonebot.adapters.telegram import Adapter as TelegramAdapter
from nonebot.adapters.telegram import Bot as TelegramBot
from nonebot.adapters.telegram.config import BotConfig
from nonebot.adapters.telegram.message import Message as TelegramMessage
from nonebot_plugin_alconna.uniseg.adapters.telegram.exporter import (
    TelegramMessageExporter,
)

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    TargetUnavailableError,
    UserRef,
    ref_to_target,
)

_SUPERGROUP_TOPIC_NAMESPACE = "Telegram:-1001234567890"


def _bot(self_id: str, adapter_name: str = "Telegram") -> Any:
    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: adapter_name),
    )


def _real_telegram_bot(self_id: str = "bot-1") -> TelegramBot:
    return TelegramBot(
        TelegramAdapter(nonebot.get_driver()),
        self_id,
        config=BotConfig(token="test-token"),
    )


def test_telegram_topic_ref_builds_thread_target() -> None:
    target = ref_to_target(
        SceneRef(
            _SUPERGROUP_TOPIC_NAMESPACE,
            SceneKind.CHANNEL_TEXT,
            "7",
        )
    )

    assert target.id == "-1001234567890"
    assert target.parent_id == ""
    assert target.channel is False
    assert target.private is False
    assert target.adapter == "Telegram"
    assert target.scope == "Telegram"
    assert target.extra["message_thread_id"] == 7
    assert target.dump()["scope"] == "Telegram"
    assert target.dump()["extra"] == {"message_thread_id": 7}
    assert target.selector is not None
    assert asyncio.run(target.selector(_real_telegram_bot("bot-1")))
    assert asyncio.run(target.selector(_real_telegram_bot("bot-2")))
    assert not asyncio.run(target.selector(_bot("bot-1", "Discord")))


def test_telegram_private_topic_ref_builds_private_thread_target() -> None:
    target = ref_to_target(SceneRef("Telegram:123", SceneKind.CHANNEL_TEXT, "7"))

    assert target.id == "123"
    assert target.parent_id == ""
    assert target.channel is False
    assert target.private is True
    assert target.adapter == "Telegram"
    assert target.scope == "Telegram"
    assert target.extra["message_thread_id"] == 7
    assert target.selector is not None
    assert asyncio.run(target.selector(_real_telegram_bot("bot-1")))
    assert not asyncio.run(target.selector(_bot("bot-1", "Discord")))


def test_telegram_topic_target_respects_explicit_bot() -> None:
    real_bot = _real_telegram_bot("bot-1")
    target = ref_to_target(
        SceneRef(
            _SUPERGROUP_TOPIC_NAMESPACE,
            SceneKind.CHANNEL_TEXT,
            "7",
        ),
        bot=real_bot,
    )

    assert target.platform is None
    assert target.selector is not None
    assert asyncio.run(target.selector(real_bot))
    assert not asyncio.run(target.selector(_real_telegram_bot("bot-2")))
    assert not asyncio.run(target.selector(_bot("bot-1", "Discord")))

    with pytest.raises(TargetUnavailableError, match="cannot route"):
        ref_to_target(
            SceneRef(
                _SUPERGROUP_TOPIC_NAMESPACE,
                SceneKind.CHANNEL_TEXT,
                "7",
            ),
            bot=_bot("bot-1", "Discord"),
        )


@pytest.mark.parametrize(
    ("namespace", "topic_id"),
    [
        ("Telegram", "7"),
        ("Telegram", "-1001234567890:7"),
        ("Telegram:0", "7"),
        ("Telegram:-01001234567890", "7"),
        ("Telegram:+123", "7"),
        (_SUPERGROUP_TOPIC_NAMESPACE, "0"),
        (_SUPERGROUP_TOPIC_NAMESPACE, "+7"),
        (_SUPERGROUP_TOPIC_NAMESPACE, "07"),
        ("Telegram:-1001234567890:other", "7"),
    ],
)
def test_telegram_topic_target_rejects_noncanonical_identity(
    namespace: str,
    topic_id: str,
) -> None:
    with pytest.raises(TargetUnavailableError, match="Telegram"):
        ref_to_target(SceneRef(namespace, SceneKind.CHANNEL_TEXT, topic_id))


@pytest.mark.parametrize(
    "ref",
    [
        UserRef("Telegram:123", "7"),
        SceneRef("Telegram:123", SceneKind.GROUP, "7"),
    ],
)
def test_telegram_topic_namespace_only_applies_to_topic_scenes(
    ref: UserRef | SceneRef,
) -> None:
    with pytest.raises(TargetUnavailableError, match="topic namespace"):
        ref_to_target(ref)


def test_telegram_exporter_receives_message_thread_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    target = ref_to_target(
        SceneRef(
            _SUPERGROUP_TOPIC_NAMESPACE,
            SceneKind.CHANNEL_TEXT,
            "7",
        )
    )
    bot = _real_telegram_bot("bot-1")
    sent: dict[str, Any] = {}

    async def send_to(chat_id: int | str, **kwargs: Any) -> None:
        sent["chat_id"] = chat_id
        sent.update(kwargs)

    monkeypatch.setattr(bot, "send_to", send_to)
    asyncio.run(
        TelegramMessageExporter().send_to(
            target,
            bot,
            TelegramMessage("hello"),
        )
    )

    assert sent["chat_id"] == "-1001234567890"
    assert sent["message_thread_id"] == 7
