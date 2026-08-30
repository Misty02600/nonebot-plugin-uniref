from types import SimpleNamespace
from typing import Annotated, Any, get_args, get_origin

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
    EventSceneRef,
    EventUserRef,
    RefContext,
    RefUnavailableError,
    SceneRef,
    UserRef,
    get_scene_ref,
    get_user_ref,
)
from nonebot_plugin_uniref._ref_context import _get_ref_context
from nonebot_plugin_uniref.params import (
    _event_ref_context,
    _event_scene_ref,
    _event_user_ref,
)


def _bot(
    self_id: str,
    adapter: str | SupportAdapter = SupportAdapter.onebot11,
) -> Any:
    adapter_name = adapter.value if isinstance(adapter, SupportAdapter) else adapter
    return SimpleNamespace(
        self_id=self_id,
        adapter=SimpleNamespace(get_name=lambda: adapter_name),
    )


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


def test_plain_context_builds_current_and_explicit_refs() -> None:
    bot = _bot("bot-1")
    session = _session()

    assert get_user_ref(bot, session) == UserRef(namespace="QQClient", id="123")
    assert get_scene_ref(bot, session) == SceneRef(
        namespace="QQClient", type="group", id="456"
    )
    refs = _get_ref_context(bot, session)
    assert refs.user("other-user") == UserRef(
        namespace="QQClient",
        id="other-user",
    )
    assert refs.scene("other-scene") == SceneRef(
        namespace="QQClient",
        type="group",
        id="other-scene",
    )


def test_ref_context_validates_required_ids_and_current_scene_type() -> None:
    bot = _bot("bot-1")
    session = _session()
    refs = _get_ref_context(bot, session)

    with pytest.raises(ValueError, match="must not be empty"):
        refs.user("")
    with pytest.raises(ValueError, match="must not be empty"):
        refs.scene("")
    with pytest.raises(RefUnavailableError, match="unsupported Uninfo scene type"):
        _get_ref_context(bot, _session(scene_type=999)).scene("scene")  # type: ignore[arg-type]


def test_same_entity_observed_by_two_bots_has_same_ref() -> None:
    first = get_user_ref(_bot("bot-1"), _session(self_id="bot-1"))
    second = get_user_ref(_bot("bot-2"), _session(self_id="bot-2"))

    assert first == second


@pytest.mark.parametrize(
    ("adapter", "scope", "expected_namespace"),
    [
        (SupportAdapter.telegram.value, SupportScope.telegram.value, "Telegram"),
        (SupportAdapter.discord, SupportScope.discord, "Discord"),
    ],
)
def test_verified_identity_sources_are_supported(
    adapter: str | SupportAdapter,
    scope: str | SupportScope,
    expected_namespace: str,
) -> None:
    ref = get_user_ref(
        _bot("bot-1", adapter),
        _session(adapter=adapter, scope=scope),
    )

    assert ref == UserRef(namespace=expected_namespace, id="123")


@pytest.mark.parametrize(
    ("adapter", "scope"),
    [
        (SupportAdapter.onebot12, SupportScope.discord),
        (SupportAdapter.satori, SupportScope.discord),
        (SupportAdapter.mirai, SupportScope.qq_client),
        ("OneBot V11", "QQClient-v2"),
        ("OneBot V11 v2", "QQClient"),
    ],
)
def test_unverified_identity_sources_are_rejected(
    adapter: str | SupportAdapter,
    scope: str | SupportScope,
) -> None:
    with pytest.raises(RefUnavailableError, match="not been verified"):
        get_user_ref(
            _bot("bot-1", adapter),
            _session(adapter=adapter, scope=scope),
        )


def test_direct_call_rejects_mismatched_bot() -> None:
    with pytest.raises(ValueError, match="does not match"):
        get_user_ref(_bot("bot-2"), _session(self_id="bot-1"))


def test_direct_call_rejects_mismatched_adapter() -> None:
    with pytest.raises(ValueError, match="adapter does not match"):
        get_user_ref(
            _bot("bot-1", SupportAdapter.discord),
            _session(),
        )


def test_telegram_topic_is_rejected_when_its_id_is_parent_local() -> None:
    session = _session(
        adapter=SupportAdapter.telegram,
        scope=SupportScope.telegram,
        scene_id="7",
        scene_type=SceneType.CHANNEL_TEXT,
        parent_scene_id="-1001",
    )

    with pytest.raises(RefUnavailableError, match="Telegram topic"):
        get_scene_ref(_bot("bot-1", SupportAdapter.telegram), session)


def test_telegram_group_still_uses_its_chat_id() -> None:
    ref = get_scene_ref(
        _bot("bot-1", SupportAdapter.telegram),
        _session(
            adapter=SupportAdapter.telegram,
            scope=SupportScope.telegram,
            scene_id="-1001",
        ),
    )

    assert ref == SceneRef(namespace="Telegram", type="group", id="-1001")


def test_parent_does_not_change_globally_unique_scene_ref() -> None:
    first = get_scene_ref(
        _bot("bot-1", SupportAdapter.discord),
        _session(
            adapter=SupportAdapter.discord,
            scope=SupportScope.discord,
            scene_type=SceneType.CHANNEL_TEXT,
            parent_scene_id="guild-1",
        ),
    )
    second = get_scene_ref(
        _bot("bot-1", SupportAdapter.discord),
        _session(
            adapter=SupportAdapter.discord,
            scope=SupportScope.discord,
            scene_type=SceneType.CHANNEL_TEXT,
            parent_scene_id="guild-2",
        ),
    )

    assert (
        first == second == SceneRef(namespace="Discord", type="channel_text", id="456")
    )


@pytest.mark.parametrize(
    ("alias", "value_type", "dependency"),
    [
        (EventUserRef, UserRef, _event_user_ref),
        (EventSceneRef, SceneRef, _event_scene_ref),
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


def test_ref_context_alias_declares_cached_dependency() -> None:
    assert get_origin(RefContext) is Annotated
    context_type, depends = get_args(RefContext)
    assert hasattr(context_type, "user")
    assert hasattr(context_type, "scene")
    assert depends.dependency is _event_ref_context
    assert depends.use_cache is True


@pytest.mark.parametrize(
    "dependency",
    [_event_ref_context, _event_user_ref, _event_scene_ref],
)
def test_event_dependencies_skip_unavailable_context(dependency: Any) -> None:
    with pytest.raises(SkippedException):
        dependency(
            _bot("bot-1", SupportAdapter.satori),
            _session(
                adapter=SupportAdapter.satori,
                scope=SupportScope.discord,
            ),
        )


def test_event_dependency_does_not_skip_conflicting_context() -> None:
    with pytest.raises(ValueError, match="Bot does not match"):
        _event_user_ref(_bot("bot-2"), _session(self_id="bot-1"))

    with pytest.raises(ValueError, match="Bot does not match"):
        _event_user_ref(
            _bot("bot-2", SupportAdapter.satori),
            _session(
                self_id="bot-1",
                adapter=SupportAdapter.satori,
                scope=SupportScope.discord,
            ),
        )
