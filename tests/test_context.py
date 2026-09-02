from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.adapters.qq.event import ChannelCreateEvent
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
    parent_scene_type: SceneType = SceneType.GUILD,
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
                Scene(id=parent_scene_id, type=parent_scene_type)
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
        namespace="QQClient", type=SceneKind.GROUP, id="456"
    )
    refs = _get_ref_context(bot, session)
    assert refs.user_ref == get_user_ref(bot, session)
    assert refs.scene_ref == get_scene_ref(bot, session)
    assert refs.build_user_ref("789") == UserRef(
        namespace="QQClient",
        id="789",
    )
    assert refs.build_scene_ref("987") == SceneRef(
        namespace="QQClient",
        type=SceneKind.GROUP,
        id="987",
    )


def test_ref_context_returns_none_for_missing_parent_scene() -> None:
    bot = _bot("bot-1")
    session = _session()
    refs = _get_ref_context(bot, session)

    assert refs.parent_scene_ref is None
    assert get_parent_scene_ref(bot, session) is None


@pytest.mark.parametrize(
    ("parent_id", "parent_type", "error", "message"),
    [
        ("789", 999, RefUnavailableError, "unsupported Uninfo scene type"),
        ("not-an-id", SceneType.GUILD, ValueError, "canonical decimal integer"),
    ],
)
def test_parent_scene_ref_rejects_unrepresentable_existing_parent(
    parent_id: str,
    parent_type: SceneType,
    error: type[Exception],
    message: str,
) -> None:
    refs = _get_ref_context(
        _bot("bot-1"),
        _session(
            parent_scene_id=parent_id,
            parent_scene_type=parent_type,
        ),
    )

    with pytest.raises(error, match=message):
        _ = refs.parent_scene_ref


def test_ref_context_validates_required_ids_and_current_scene_type() -> None:
    bot = _bot("bot-1")
    session = _session()
    refs = _get_ref_context(bot, session)

    with pytest.raises(ValueError, match="must not be empty"):
        refs.build_user_ref("")
    with pytest.raises(ValueError, match="must not be empty"):
        refs.build_scene_ref("")
    with pytest.raises(RefUnavailableError, match="unsupported Uninfo scene type"):
        _get_ref_context(bot, _session(scene_type=999)).build_scene_ref(  # type: ignore[arg-type]
            "scene"
        )


@pytest.mark.parametrize(
    ("adapter", "scope"),
    [
        (SupportAdapter.onebot11, SupportScope.qq_client),
        (SupportAdapter.telegram, SupportScope.telegram),
        (SupportAdapter.discord, SupportScope.discord),
    ],
)
def test_ref_context_rejects_invalid_known_platform_ids(
    adapter: SupportAdapter,
    scope: SupportScope,
) -> None:
    refs = _get_ref_context(
        _bot("bot-1", adapter),
        _session(adapter=adapter, scope=scope),
    )

    with pytest.raises(ValueError, match="canonical decimal integer"):
        refs.build_user_ref("not-an-id")
    with pytest.raises(ValueError, match="canonical decimal integer"):
        refs.build_scene_ref("123:456")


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


def test_direct_call_rejects_event_from_another_adapter() -> None:
    event = ChannelCreateEvent.model_validate(
        {
            "id": "channel-1",
            "guild_id": "guild-1",
            "name": "channel",
            "type": 10005,
            "sub_type": 0,
            "position": 0,
            "op_user_id": "operator-1",
        }
    )

    with pytest.raises(ValueError, match="Event does not match"):
        get_user_ref(_bot("bot-1"), _session(), event)


def test_telegram_group_still_uses_its_chat_id() -> None:
    ref = get_scene_ref(
        _bot("bot-1", SupportAdapter.telegram),
        _session(
            adapter=SupportAdapter.telegram,
            scope=SupportScope.telegram,
            scene_id="-1001",
        ),
    )

    assert ref == SceneRef(
        namespace="Telegram",
        type=SceneKind.GROUP,
        id="-1001",
    )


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
        first
        == second
        == SceneRef(
            namespace="Discord",
            type=SceneKind.CHANNEL_TEXT,
            id="456",
        )
    )
