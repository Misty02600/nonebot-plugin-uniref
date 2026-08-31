import asyncio
from types import SimpleNamespace
from typing import Any

import pytest

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    TargetUnavailableError,
    UserRef,
    ref_to_target,
)

_APP_NAMESPACE = "Feishu:cli_app_1"
_GROUP_NAMESPACE = "Feishu"


def _bot(
    app_id: str,
    *,
    adapter_name: str = "Feishu",
    is_lark: bool = False,
) -> Any:
    return SimpleNamespace(
        self_id=app_id,
        adapter=SimpleNamespace(get_name=lambda: adapter_name),
        bot_config=SimpleNamespace(is_lark=is_lark),
    )


@pytest.mark.parametrize(
    ("ref", "private"),
    [
        (UserRef(_APP_NAMESPACE, "ou_user_1"), True),
        (SceneRef(_APP_NAMESPACE, SceneKind.PRIVATE, "ou_user_1"), True),
        (SceneRef(_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"), False),
    ],
)
def test_feishu_ref_builds_target(
    ref: UserRef | SceneRef,
    private: bool,
) -> None:
    target = ref_to_target(ref)

    assert target.id == ref.id
    assert target.channel is False
    assert target.private is private
    assert target.self_id is None
    assert target.adapter == "Feishu"
    assert target.scope == "Feishu"


def test_feishu_explicit_bot_respects_identity_authority() -> None:
    with pytest.raises(TargetUnavailableError, match="AppID"):
        ref_to_target(
            UserRef(_APP_NAMESPACE, "ou_user_1"),
            bot=_bot("cli_app_2"),
        )

    target = ref_to_target(
        SceneRef(_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
        bot=_bot("cli_app_2"),
    )
    assert target.self_id is None
    assert target.selector is not None
    assert asyncio.run(target.selector(_bot("cli_app_2")))
    assert not asyncio.run(target.selector(_bot("cli_app_1")))


@pytest.mark.parametrize(
    "bot",
    [
        _bot("cli_app_1", is_lark=True),
        _bot("cli_app_1", adapter_name="OneBot V11"),
    ],
)
def test_feishu_target_rejects_wrong_product_or_adapter(bot: Any) -> None:
    with pytest.raises(TargetUnavailableError):
        ref_to_target(UserRef(_APP_NAMESPACE, "ou_user_1"), bot=bot)


@pytest.mark.parametrize(
    ("ref", "candidate", "expected"),
    [
        (UserRef(_APP_NAMESPACE, "ou_user_1"), _bot("cli_app_1"), True),
        (UserRef(_APP_NAMESPACE, "ou_user_1"), _bot("cli_app_2"), False),
        (
            UserRef(_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True),
            False,
        ),
        (
            SceneRef(_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app"),
            True,
        ),
        (
            SceneRef(_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app", is_lark=True),
            False,
        ),
    ],
)
def test_feishu_target_selector_respects_product_and_app(
    ref: UserRef | SceneRef,
    candidate: Any,
    expected: bool,
) -> None:
    target = ref_to_target(ref)

    assert target.selector is not None
    assert asyncio.run(target.selector(candidate)) is expected


@pytest.mark.parametrize(
    "ref",
    [
        UserRef("Feishu", "ou_user_1"),
        UserRef("Feishu:", "ou_user_1"),
        UserRef("FeishuX:cli_app_1", "ou_user_1"),
        SceneRef(_APP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
        SceneRef(_GROUP_NAMESPACE, SceneKind.PRIVATE, "ou_user_1"),
        SceneRef(_APP_NAMESPACE, SceneKind.CHANNEL_TEXT, "oc_chat_1"),
    ],
)
def test_invalid_feishu_target_is_rejected(ref: UserRef | SceneRef) -> None:
    with pytest.raises(TargetUnavailableError):
        ref_to_target(ref)
