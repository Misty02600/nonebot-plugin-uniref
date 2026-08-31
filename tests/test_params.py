import asyncio
from types import SimpleNamespace
from typing import Annotated, Any, get_args, get_origin

import nonebot
import pytest
from nonebot.adapters import Adapter, Bot, Event, Message, MessageSegment
from nonebot.dependencies import Dependent
from nonebot.exception import SkippedException
from nonebot.matcher import Matcher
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
    SceneRef,
    UserRef,
)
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
) -> Session:
    return Session(
        self_id=self_id,
        adapter=adapter,
        scope=scope,
        user=User(id="123"),
        scene=Scene(id="456", type=SceneType.GROUP),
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
def test_event_dependencies_skip_missing_session(dependency: Any) -> None:
    with pytest.raises(SkippedException):
        dependency(_bot("bot-1"), None)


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


class _UnsupportedAdapter(Adapter):
    @classmethod
    def get_name(cls) -> str:
        return "No Uninfo Fetcher"

    async def _call_api(self, bot: Bot, api: str, **data: Any) -> Any:
        raise NotImplementedError


class _UnsupportedBot(Bot):
    async def send(
        self,
        event: Event,
        message: str | Message | MessageSegment,
        **kwargs: Any,
    ) -> Any:
        raise NotImplementedError


class _UnsupportedEvent(Event):
    def get_type(self) -> str:
        return "notice"

    def get_event_name(self) -> str:
        return "unsupported"

    def get_event_description(self) -> str:
        return "event without an Uninfo fetcher"

    def get_user_id(self) -> str:
        return "123"

    def get_session_id(self) -> str:
        return "unsupported"

    def get_message(self) -> Message:
        raise ValueError("this event has no message")

    def is_tome(self) -> bool:
        return False


def test_event_user_ref_skips_when_uninfo_dependency_returns_none() -> None:
    async def handler(user: EventUserRef) -> None:
        assert user

    dependent = Dependent.parse(
        call=handler,
        allow_types=Matcher.HANDLER_PARAM_TYPES,
    )
    bot = _UnsupportedBot(_UnsupportedAdapter(nonebot.get_driver()), "bot-1")

    async def solve() -> None:
        await dependent.solve(bot=bot, event=_UnsupportedEvent(), state={})

    with (
        pytest.warns(RuntimeWarning, match="No Uninfo Fetcher"),
        pytest.raises(BaseExceptionGroup) as exc_info,
    ):
        asyncio.run(solve())

    assert any(
        isinstance(error, SkippedException) for error in exc_info.value.exceptions
    )
