from types import SimpleNamespace
from typing import Annotated, Any, get_args, get_origin

import pytest
from nonebot_plugin_uninfo import (
    Scene,
    SceneType,
    Session,
    SupportAdapter,
    SupportScope,
    User,
)

from nonebot_plugin_uniref import (
    EventSceneRef,
    EventUserRef,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)


def _bot(self_id: str) -> Any:
    return SimpleNamespace(self_id=self_id)


def _session(
    *,
    self_id: str = "bot-1",
    adapter: str | SupportAdapter = SupportAdapter.onebot11,
    scope: str | SupportScope = SupportScope.qq_client,
    user_id: str = "123",
    scene_id: str = "456",
    scene_type: SceneType = SceneType.GROUP,
    parent_scene_id: str | None = None,
) -> Session:
    return Session(
        self_id=self_id,
        adapter=adapter,
        scope=scope,
        user=User(id=user_id),
        scene=Scene(
            id=scene_id,
            type=scene_type,
            parent=(
                Scene(id=parent_scene_id, type=SceneType.GUILD)
                if parent_scene_id is not None
                else None
            ),
        ),
    )


def test_get_refs_from_known_uninfo_scope() -> None:
    bot = _bot("bot-1")
    session = _session()

    assert get_user_ref(bot, session) == UserRef(scope="QQClient", id="123")
    assert get_scene_ref(bot, session) == SceneRef(
        scope="QQClient", type="group", id="456"
    )


def test_same_entity_observed_by_two_bots_has_same_ref() -> None:
    first = get_user_ref(_bot("bot-1"), _session(self_id="bot-1"))
    second = get_user_ref(_bot("bot-2"), _session(self_id="bot-2"))

    assert first == second


@pytest.mark.parametrize(
    ("adapter", "scope", "expected_scope"),
    [
        (SupportAdapter.telegram.value, SupportScope.telegram.value, "Telegram"),
        (SupportAdapter.discord, SupportScope.discord, "Discord"),
    ],
)
def test_verified_identity_sources_are_supported(
    adapter: str | SupportAdapter,
    scope: str | SupportScope,
    expected_scope: str,
) -> None:
    ref = get_user_ref(
        _bot("bot-1"),
        _session(adapter=adapter, scope=scope),
    )

    assert ref == UserRef(scope=expected_scope, id="123")


@pytest.mark.parametrize(
    ("adapter", "scope"),
    [
        (SupportAdapter.onebot12, SupportScope.discord),
        (SupportAdapter.satori, SupportScope.discord),
        (SupportAdapter.mirai, SupportScope.qq_client),
    ],
)
def test_unverified_identity_sources_are_rejected(
    adapter: SupportAdapter, scope: SupportScope
) -> None:
    with pytest.raises(ValueError, match="not been verified"):
        get_user_ref(
            _bot("bot-1"),
            _session(adapter=adapter, scope=scope),
        )


def test_direct_call_rejects_mismatched_bot() -> None:
    with pytest.raises(ValueError, match="does not match"):
        get_user_ref(_bot("bot-2"), _session(self_id="bot-1"))


def test_telegram_topic_is_rejected_when_its_id_is_parent_local() -> None:
    session = _session(
        adapter=SupportAdapter.telegram,
        scope=SupportScope.telegram,
        scene_id="7",
        scene_type=SceneType.CHANNEL_TEXT,
        parent_scene_id="-1001",
    )

    with pytest.raises(ValueError, match="Telegram topic"):
        get_scene_ref(_bot("bot-1"), session)


def test_telegram_group_still_uses_its_chat_id() -> None:
    ref = get_scene_ref(
        _bot("bot-1"),
        _session(
            adapter=SupportAdapter.telegram,
            scope=SupportScope.telegram,
            scene_id="-1001",
        ),
    )

    assert ref == SceneRef(scope="Telegram", type="group", id="-1001")


def test_parent_does_not_change_globally_unique_scene_ref() -> None:
    first = get_scene_ref(
        _bot("bot-1"),
        _session(
            adapter=SupportAdapter.discord,
            scope=SupportScope.discord,
            scene_type=SceneType.CHANNEL_TEXT,
            parent_scene_id="guild-1",
        ),
    )
    second = get_scene_ref(
        _bot("bot-1"),
        _session(
            adapter=SupportAdapter.discord,
            scope=SupportScope.discord,
            scene_type=SceneType.CHANNEL_TEXT,
            parent_scene_id="guild-2",
        ),
    )

    assert first == second == SceneRef(scope="Discord", type="channel_text", id="456")


@pytest.mark.parametrize(
    ("alias", "value_type", "dependency"),
    [
        (EventUserRef, UserRef, get_user_ref),
        (EventSceneRef, SceneRef, get_scene_ref),
    ],
)
def test_event_ref_alias_declares_cached_dependency(
    alias: Any, value_type: type, dependency: Any
) -> None:
    assert get_origin(alias) is Annotated
    annotated_type, depends = get_args(alias)
    assert annotated_type is value_type
    assert depends.dependency is dependency
    assert depends.use_cache is True
