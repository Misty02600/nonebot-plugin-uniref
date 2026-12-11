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

_FEISHU_APP_NAMESPACE = "Feishu:cli_app_1"
_FEISHU_GROUP_NAMESPACE = "Feishu"
_LARK_APP_NAMESPACE = "Lark:cli_app_1"
_LARK_GROUP_NAMESPACE = "Lark"
_UNSET = object()


def _bot(
    app_id: Any,
    *,
    adapter_name: str = "Feishu",
    is_lark: Any = False,
    api_base: Any = _UNSET,
) -> Any:
    config_kwargs: dict[str, Any] = {}
    if is_lark is not _UNSET:
        config_kwargs["is_lark"] = is_lark
    if api_base is not _UNSET:
        config_kwargs["api_base"] = api_base
    return SimpleNamespace(
        self_id=app_id,
        adapter=SimpleNamespace(get_name=lambda: adapter_name),
        bot_config=SimpleNamespace(**config_kwargs),
    )


@pytest.mark.parametrize(
    ("ref", "private"),
    [
        (UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"), True),
        (SceneRef(_FEISHU_APP_NAMESPACE, SceneKind.PRIVATE, "ou_user_1"), True),
        (SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"), False),
        (UserRef(_LARK_APP_NAMESPACE, "ou_user_1"), True),
        (UserRef("Lark:cli:app_1", "ou_user_1"), True),
        (SceneRef(_LARK_APP_NAMESPACE, SceneKind.PRIVATE, "ou_user_1"), True),
        (SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"), False),
    ],
)
def test_feishu_and_lark_ref_builds_target(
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


@pytest.mark.parametrize(
    ("app_namespace", "group_namespace", "is_lark"),
    [
        (_FEISHU_APP_NAMESPACE, _FEISHU_GROUP_NAMESPACE, False),
        (_LARK_APP_NAMESPACE, _LARK_GROUP_NAMESPACE, True),
    ],
)
def test_feishu_and_lark_explicit_bot_respects_identity_authority(
    app_namespace: str,
    group_namespace: str,
    is_lark: bool,
) -> None:
    with pytest.raises(TargetUnavailableError, match="AppID"):
        ref_to_target(
            UserRef(app_namespace, "ou_user_1"),
            bot=_bot("cli_app_2", is_lark=is_lark),
        )

    user_target = ref_to_target(
        UserRef(app_namespace, "ou_user_1"),
        bot=_bot("cli_app_1", is_lark=is_lark),
    )
    assert user_target.self_id is None
    assert user_target.selector is not None
    assert asyncio.run(user_target.selector(_bot("cli_app_1", is_lark=is_lark)))
    assert not asyncio.run(user_target.selector(_bot("cli_app_2", is_lark=is_lark)))
    assert not asyncio.run(user_target.selector(_bot("cli_app_1", is_lark=not is_lark)))

    group_target = ref_to_target(
        SceneRef(group_namespace, SceneKind.GROUP, "oc_chat_1"),
        bot=_bot("cli_app_2", is_lark=is_lark),
    )
    assert group_target.self_id is None
    assert group_target.selector is not None
    assert asyncio.run(group_target.selector(_bot("cli_app_2", is_lark=is_lark)))
    assert not asyncio.run(group_target.selector(_bot("cli_app_1", is_lark=is_lark)))
    assert not asyncio.run(
        group_target.selector(_bot("cli_app_2", is_lark=not is_lark))
    )
    assert not asyncio.run(
        group_target.selector(
            _bot("cli_app_2", is_lark=is_lark, api_base="https://open.example.com")
        )
    )


@pytest.mark.parametrize(
    ("ref", "bot"),
    [
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True),
        ),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", adapter_name="OneBot V11"),
        ),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=False, api_base="https://open.example.com"),
        ),
        (
            SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("cli_app_1", is_lark=False, api_base="https://open.example.com"),
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=False),
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", adapter_name="OneBot V11", is_lark=True),
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True, api_base="https://open.example.com"),
        ),
        (
            SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("cli_app_1", is_lark=True, api_base="https://open.example.com"),
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=1),
        ),
        (
            SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("", is_lark=False),
        ),
        (
            SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot(None, is_lark=True),
        ),
    ],
)
def test_feishu_and_lark_target_rejects_wrong_product_adapter_or_endpoint(
    ref: UserRef | SceneRef,
    bot: Any,
) -> None:
    with pytest.raises(TargetUnavailableError):
        ref_to_target(ref, bot=bot)


@pytest.mark.parametrize(
    ("ref", "candidate", "expected"),
    [
        (UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"), _bot("cli_app_1"), True),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", api_base=None),
            True,
        ),
        (UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"), _bot("cli_app_2"), False),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True),
            False,
        ),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", api_base="https://open.example.com"),
            False,
        ),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", adapter_name="OneBot V11"),
            False,
        ),
        (
            UserRef(_FEISHU_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=0),
            False,
        ),
        (
            SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app"),
            True,
        ),
        (
            SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app", is_lark=True),
            False,
        ),
        (
            SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app", api_base="https://open.example.com"),
            False,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True),
            True,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True, api_base=None),
            True,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_2", is_lark=True),
            False,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=False),
            False,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=True, api_base="https://open.example.com"),
            False,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", adapter_name="OneBot V11", is_lark=True),
            False,
        ),
        (
            UserRef(_LARK_APP_NAMESPACE, "ou_user_1"),
            _bot("cli_app_1", is_lark=1),
            False,
        ),
        (
            SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app", is_lark=True),
            True,
        ),
        (
            SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app", is_lark=False),
            False,
        ),
        (
            SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
            _bot("any-app", is_lark=True, api_base="https://open.example.com"),
            False,
        ),
    ],
)
def test_feishu_and_lark_target_selector_respects_product_app_and_endpoint(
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
        SceneRef(_FEISHU_APP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
        SceneRef(_FEISHU_GROUP_NAMESPACE, SceneKind.PRIVATE, "ou_user_1"),
        SceneRef(_FEISHU_APP_NAMESPACE, SceneKind.CHANNEL_TEXT, "oc_chat_1"),
        UserRef("Lark", "ou_user_1"),
        UserRef("Lark:", "ou_user_1"),
        UserRef("LarkX:cli_app_1", "ou_user_1"),
        SceneRef(_LARK_APP_NAMESPACE, SceneKind.GROUP, "oc_chat_1"),
        SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.PRIVATE, "ou_user_1"),
        SceneRef(_LARK_APP_NAMESPACE, SceneKind.CHANNEL_TEXT, "oc_chat_1"),
        SceneRef(_LARK_GROUP_NAMESPACE, SceneKind.CHANNEL_TEXT, "oc_chat_1"),
    ],
)
def test_invalid_feishu_and_lark_target_is_rejected(ref: UserRef | SceneRef) -> None:
    with pytest.raises(TargetUnavailableError):
        ref_to_target(ref)
