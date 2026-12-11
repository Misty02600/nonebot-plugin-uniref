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

_C2C_USER_NAMESPACE = "QQAPI:app-1:c2c"
_SCENE_NAMESPACE = "QQAPI:app-1"
_MEMBER_NAMESPACE = "QQAPI:app-1:group:group-1"
_GUILD_USER_NAMESPACE = "QQAPI:app-1:guild:guild-1"


_UNSET = object()


def _bot(self_id: str, adapter_name: str, *, platform: Any = _UNSET) -> Any:
    kwargs: dict[str, Any] = {
        "self_id": self_id,
        "adapter": SimpleNamespace(get_name=lambda: adapter_name),
    }
    if platform is not _UNSET:
        kwargs["platform"] = platform
    return SimpleNamespace(**kwargs)


@pytest.mark.parametrize(
    ("ref", "target_id", "channel", "private", "parent_id"),
    [
        (UserRef(_C2C_USER_NAMESPACE, "user-1"), "user-1", False, True, ""),
        (
            UserRef(_GUILD_USER_NAMESPACE, "user-1"),
            "user-1",
            True,
            True,
            "guild-1",
        ),
        (
            SceneRef(_SCENE_NAMESPACE, SceneKind.PRIVATE, "user-1"),
            "user-1",
            False,
            True,
            "",
        ),
        (
            SceneRef(_SCENE_NAMESPACE, SceneKind.GROUP, "group-1"),
            "group-1",
            False,
            False,
            "",
        ),
        (
            SceneRef(_SCENE_NAMESPACE, SceneKind.CHANNEL_TEXT, "channel-1"),
            "channel-1",
            True,
            False,
            "",
        ),
    ],
)
def test_qqapi_ref_builds_app_bound_target(
    ref: UserRef | SceneRef,
    target_id: str,
    channel: bool,
    private: bool,
    parent_id: str,
) -> None:
    target = ref_to_target(ref)

    assert target.id == target_id
    assert target.channel is channel
    assert target.private is private
    assert target.parent_id == parent_id
    assert target.adapter == "QQ"
    assert target.scope == "QQAPI"
    assert target.self_id is None


def test_qqapi_group_member_is_persistable_but_not_routable() -> None:
    with pytest.raises(TargetUnavailableError, match="cannot be converted"):
        ref_to_target(UserRef(_MEMBER_NAMESPACE, "member-openid"))


def test_qqapi_group_scope_named_c2c_is_not_parsed_as_c2c() -> None:
    with pytest.raises(TargetUnavailableError, match="cannot be converted"):
        ref_to_target(UserRef("QQAPI:app-1:group:c2c", "member-openid"))


def test_qqapi_explicit_bot_sets_platform_without_self_id() -> None:
    bot = _bot("app-1", "QQ", platform="qq")
    target = ref_to_target(
        UserRef(_C2C_USER_NAMESPACE, "user-1"),
        bot=bot,
    )

    assert target.self_id is None
    assert target.platform == ["qq"]
    assert target.selector is not None
    assert asyncio.run(target.selector(bot))
    assert not asyncio.run(target.selector(_bot("app-2", "QQ", platform="qq")))
    assert not asyncio.run(target.selector(_bot("app-1", "QQ", platform="other")))


@pytest.mark.parametrize(
    ("bot", "message"),
    [
        (_bot("app-2", "QQ"), "AppID"),
        (_bot("app-1", "OneBot V11"), "cannot route"),
    ],
)
def test_qqapi_ref_rejects_incompatible_explicit_bot(
    bot: Any,
    message: str,
) -> None:
    with pytest.raises(TargetUnavailableError, match=message):
        ref_to_target(UserRef(_C2C_USER_NAMESPACE, "user-1"), bot=bot)


@pytest.mark.parametrize(
    ("candidate", "expected"),
    [
        (_bot("app-1", "QQ", platform="qq"), True),
        (_bot("app-2", "QQ", platform="qq"), False),
        (_bot("app-1", "OneBot V11", platform="qq"), False),
    ],
)
def test_qqapi_target_selector_requires_qq_adapter_and_app(
    candidate: Any,
    expected: bool,
) -> None:
    target = ref_to_target(UserRef(_C2C_USER_NAMESPACE, "user-1"))

    assert target.selector is not None
    assert asyncio.run(target.selector(candidate)) is expected


@pytest.mark.parametrize(
    "ref",
    [
        UserRef("QQAPI", "user-1"),
        UserRef("QQAPI:unknown:app-1", "user-1"),
        UserRef("QQAPI:c2c:", "user-1"),
        UserRef("QQAPI:c2c:app-1", "user-1"),
        UserRef("QQAPI:group:app-1", "user-1"),
        UserRef("QQAPI:guild:app-1", "user-1"),
        UserRef("QQAPI:guild:", "guild-1:user-1"),
        UserRef("QQAPI::c2c", "user-1"),
        UserRef("QQAPI:app-1:group", "user-1"),
        UserRef("QQAPI:app-1:guild", "guild-1:user-1"),
        SceneRef("QQAPI", SceneKind.PRIVATE, "user-1"),
        SceneRef("QQAPI:", SceneKind.GROUP, "group-1"),
        SceneRef("QQAPI:app-1:c2c", SceneKind.PRIVATE, "user-1"),
        SceneRef("QQAPI:app:1", SceneKind.GROUP, "group-1"),
        SceneRef(_SCENE_NAMESPACE, SceneKind.CHANNEL_VOICE, "channel-1"),
    ],
)
def test_invalid_qqapi_target_is_rejected(ref: UserRef | SceneRef) -> None:
    with pytest.raises(TargetUnavailableError):
        ref_to_target(ref)
