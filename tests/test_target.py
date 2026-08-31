import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from nonebot_plugin_alconna import SerializeFailed, UniMessage

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    TargetUnavailableError,
    UserRef,
    ref_to_target,
)


def _bot(self_id: str, adapter_name: str, *, platform: str | None = None) -> Any:
    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: adapter_name),
        platform=platform,
    )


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
            SceneRef(namespace="Telegram", type=SceneKind.GROUP, id="-456"),
            False,
            False,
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


def test_explicit_bot_binds_target() -> None:
    target = ref_to_target(
        UserRef(namespace="Discord", id="123"),
        bot=_bot("bot-1", "Discord", platform="discord"),
    )

    assert target.self_id is None
    assert target.platform == ["discord"]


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
