from types import SimpleNamespace
from typing import Any

import pytest

from nonebot_plugin_uniref import (
    SceneRef,
    TargetUnavailableError,
    UserRef,
    decode_ref,
    to_target,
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
        (UserRef(scope="QQClient", id="123"), "OneBot V11"),
        (UserRef(scope="Telegram", id="123"), "Telegram"),
        (UserRef(scope="Discord", id="123"), "Discord"),
    ],
)
def test_user_ref_converts_to_private_target(
    ref: UserRef,
    expected_adapter: str,
) -> None:
    target = to_target(ref)

    assert target.id == ref.id
    assert target.private is True
    assert target.channel is False
    assert target.adapter == expected_adapter
    assert target.scope == ref.scope
    assert target.self_id is None


@pytest.mark.parametrize(
    ("ref", "channel", "private"),
    [
        (SceneRef(scope="QQClient", type="private", id="123"), False, True),
        (SceneRef(scope="QQClient", type="group", id="456"), False, False),
        (SceneRef(scope="Telegram", type="group", id="456"), False, False),
        (
            SceneRef(scope="Discord", type="channel_text", id="456"),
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
    target = to_target(ref)

    assert target.id == ref.id
    assert target.channel is channel
    assert target.private is private


def test_decoded_ref_can_rebuild_same_target_address() -> None:
    value = "uniref:v1:scene:Discord:channel_text:456"

    first = to_target(decode_ref(value))
    second = to_target(decode_ref(value))

    assert first.dump() == second.dump()


def test_explicit_bot_binds_target() -> None:
    target = to_target(
        UserRef(scope="Discord", id="123"),
        bot=_bot("bot-1", "Discord", platform="discord"),
    )

    assert target.self_id == "bot-1"
    assert target.platform == ["discord"]


def test_mismatched_bot_is_rejected() -> None:
    with pytest.raises(TargetUnavailableError, match="cannot route"):
        to_target(
            UserRef(scope="Telegram", id="123"),
            bot=_bot("bot-1", "Discord"),
        )


@pytest.mark.parametrize(
    "ref",
    [
        UserRef(scope="QQAPI", id="123"),
        SceneRef(scope="QQClient", type="channel_text", id="456"),
        SceneRef(scope="Discord", type="guild", id="456"),
    ],
)
def test_unsupported_target_shape_is_rejected(
    ref: UserRef | SceneRef,
) -> None:
    with pytest.raises(TargetUnavailableError):
        to_target(ref)


def test_to_target_rejects_unknown_ref_type() -> None:
    with pytest.raises(TypeError, match="unsupported ref"):
        to_target(object())  # type: ignore[arg-type]
