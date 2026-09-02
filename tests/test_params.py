import asyncio
from types import SimpleNamespace
from typing import Annotated, Any, get_args, get_origin

import nonebot
import pytest
from nonebot.adapters import Adapter, Bot, Event, Message, MessageSegment
from nonebot.dependencies import Dependent
from nonebot.exception import SkippedException
from nonebot.matcher import Matcher
from nonebot.utils import run_coro_with_catch
from nonebot_plugin_uninfo import (
    Scene,
    SceneType,
    Session,
    SupportAdapter,
    SupportScope,
    User,
)

from nonebot_plugin_uniref import RefContext
from nonebot_plugin_uniref.params import _event_ref_context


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


def test_ref_context_alias_declares_cached_dependency() -> None:
    assert get_origin(RefContext) is Annotated
    context_type, depends = get_args(RefContext)
    for name in (
        "user_ref",
        "scene_ref",
        "parent_scene_ref",
        "build_user_ref",
        "build_scene_ref",
    ):
        assert hasattr(context_type, name)
    assert depends.dependency is _event_ref_context
    assert depends.use_cache is True


def test_ref_context_dependency_skips_unavailable_context() -> None:
    with pytest.raises(SkippedException):
        _event_ref_context(
            _bot("bot-1", SupportAdapter.satori),
            _session(
                adapter=SupportAdapter.satori,
                scope=SupportScope.discord,
            ),
        )


def test_event_dependency_does_not_skip_conflicting_context() -> None:
    with pytest.raises(ValueError, match="Bot does not match"):
        _event_ref_context(_bot("bot-2"), _session(self_id="bot-1"))

    with pytest.raises(ValueError, match="Bot does not match"):
        _event_ref_context(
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


def test_ref_context_skips_when_uninfo_dependency_returns_none() -> None:
    async def handler(refs: RefContext) -> None:
        assert refs

    dependent = Dependent.parse(
        call=handler,
        allow_types=Matcher.HANDLER_PARAM_TYPES,
    )
    bot = _UnsupportedBot(_UnsupportedAdapter(nonebot.get_driver()), "bot-1")

    async def solve() -> object:
        return await run_coro_with_catch(
            dependent.solve(bot=bot, event=_UnsupportedEvent(), state={}),
            (SkippedException,),
        )

    with pytest.warns(RuntimeWarning, match="No Uninfo Fetcher"):
        result = asyncio.run(solve())

    assert result is None
