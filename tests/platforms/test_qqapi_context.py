from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.exception import SkippedException
from nonebot_plugin_uninfo import (
    Scene,
    SceneType,
    Session,
    SupportAdapter,
    SupportScope,
    User,
)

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


def _bot(app_id: str) -> Any:
    return SimpleNamespace(
        self_id=app_id,
        adapter=SimpleNamespace(get_name=lambda: "QQ"),
    )


def _session(
    *,
    app_id: str,
    user_id: str,
    scene_id: str,
    scene_type: SceneType,
    parent_id: str | None = None,
) -> Session:
    return Session(
        self_id=app_id,
        adapter=SupportAdapter.qq,
        scope=SupportScope.qq_api,
        user=User(id=user_id),
        scene=Scene(
            id=scene_id,
            type=scene_type,
            parent=(
                Scene(id=parent_id, type=SceneType.GUILD)
                if parent_id is not None
                else None
            ),
        ),
    )


def test_qqapi_c2c_context_uses_app_local_user_openid() -> None:
    app_id = "应用一/%"
    session = _session(
        app_id=app_id,
        user_id="user-openid",
        scene_id="user-openid",
        scene_type=SceneType.PRIVATE,
    )
    bot = _bot(app_id)
    user_namespace = "QQAPI:应用一/%:c2c"
    scene_namespace = "QQAPI:应用一/%"

    assert get_user_ref(bot, session) == UserRef(user_namespace, "user-openid")
    assert get_scene_ref(bot, session) == SceneRef(
        scene_namespace,
        SceneKind.PRIVATE,
        "user-openid",
    )

    refs = _get_ref_context(bot, session)
    assert refs.build_user_ref("other-user") == UserRef(user_namespace, "other-user")
    assert refs.build_scene_ref("other-user") == SceneRef(
        scene_namespace,
        SceneKind.PRIVATE,
        "other-user",
    )


def test_qqapi_group_context_separates_member_and_scene_families() -> None:
    app_id = "app-1"
    session = _session(
        app_id=app_id,
        user_id="member-openid",
        scene_id="group-openid",
        scene_type=SceneType.GROUP,
    )
    bot = _bot(app_id)
    user_namespace = "QQAPI:app-1:group:group-openid"
    scene_namespace = "QQAPI:app-1"

    user_ref = get_user_ref(bot, session)
    assert user_ref == UserRef(user_namespace, "member-openid")
    assert user_ref != UserRef("QQAPI:app-1:c2c", "member-openid")
    assert get_scene_ref(bot, session) == SceneRef(
        scene_namespace,
        SceneKind.GROUP,
        "group-openid",
    )

    refs = _get_ref_context(bot, session)
    assert refs.build_user_ref("other-member") == UserRef(
        user_namespace,
        "other-member",
    )
    assert refs.build_scene_ref("other-group") == SceneRef(
        scene_namespace,
        SceneKind.GROUP,
        "other-group",
    )


@pytest.mark.parametrize(
    ("app_id", "group_openid"),
    [("app-1", "group-2"), ("app-2", "group-1")],
)
def test_qqapi_group_member_identity_is_scoped_by_app_and_group(
    app_id: str,
    group_openid: str,
) -> None:
    def member_ref(app: str, group: str) -> UserRef:
        session = _session(
            app_id=app,
            user_id="same-member-openid",
            scene_id=group,
            scene_type=SceneType.GROUP,
        )
        return get_user_ref(_bot(app), session)

    assert member_ref("app-1", "group-1") != member_ref(app_id, group_openid)


@pytest.mark.parametrize(
    ("user_id", "scene_id", "parent_id"),
    [
        ("user-openid", "different-openid", None),
        ("user-openid", "user-openid", "parent"),
    ],
)
def test_qqapi_rejects_invalid_c2c_user_shapes(
    user_id: str,
    scene_id: str,
    parent_id: str | None,
) -> None:
    session = _session(
        app_id="app-1",
        user_id=user_id,
        scene_id=scene_id,
        scene_type=SceneType.PRIVATE,
        parent_id=parent_id,
    )

    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_user_ref(_bot("app-1"), session)


@pytest.mark.parametrize(
    ("scene_type", "user_id", "scene_id", "parent_id"),
    [
        (SceneType.PRIVATE, "user", "different", None),
        (SceneType.GROUP, "user", "group", "parent"),
        (SceneType.GUILD, "user", "guild", None),
        (SceneType.CHANNEL_TEXT, "user", "channel", "guild"),
    ],
)
def test_qqapi_rejects_unsupported_scene_shapes(
    scene_type: SceneType,
    user_id: str,
    scene_id: str,
    parent_id: str | None,
) -> None:
    bot = _bot("app-1")
    session = _session(
        app_id="app-1",
        user_id=user_id,
        scene_id=scene_id,
        scene_type=scene_type,
        parent_id=parent_id,
    )

    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_scene_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_user_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="unsupported QQAPI scene shape"):
        get_parent_scene_ref(bot, session)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session)


def test_qqapi_group_member_rejects_ambiguous_group_authority() -> None:
    session = _session(
        app_id="app-1",
        user_id="member-openid",
        scene_id="group:openid",
        scene_type=SceneType.GROUP,
    )
    bot = _bot("app-1")

    assert get_scene_ref(bot, session) == SceneRef(
        "QQAPI:app-1",
        SceneKind.GROUP,
        "group:openid",
    )
    with pytest.raises(RefUnavailableError, match="group_openid must not contain"):
        get_user_ref(bot, session)


def test_qqapi_rejects_ambiguous_app_id_in_namespace() -> None:
    app_id = "app:group"
    session = _session(
        app_id=app_id,
        user_id="user-openid",
        scene_id="user-openid",
        scene_type=SceneType.PRIVATE,
    )
    bot = _bot(app_id)

    with pytest.raises(RefUnavailableError, match="AppID must not contain"):
        get_user_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="AppID must not contain"):
        get_scene_ref(bot, session)
