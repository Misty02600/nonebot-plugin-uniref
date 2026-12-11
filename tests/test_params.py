import asyncio
from types import SimpleNamespace
from typing import Any

import nonebot
import pytest
from nonebot.adapters import Adapter, Bot, Event, Message, MessageSegment
from nonebot.adapters.onebot.v11 import Adapter as OneBotV11Adapter
from nonebot.adapters.onebot.v11 import Bot as OneBotV11Bot
from nonebot.adapters.onebot.v11.event import PrivateMessageEvent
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

from nonebot_plugin_uniref import RefContext, SceneKind, SceneRef, UserRef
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


def test_ref_context_dependency_injects_refs_for_supported_event() -> None:
    captured: dict[str, object] = {}

    async def handler(refs: RefContext) -> None:
        captured["user"] = refs.user_ref
        captured["scene"] = refs.scene_ref

    dependent = Dependent.parse(
        call=handler,
        allow_types=Matcher.HANDLER_PARAM_TYPES,
    )
    bot = OneBotV11Bot(OneBotV11Adapter(nonebot.get_driver()), "10000")
    event = PrivateMessageEvent.model_validate(
        {
            "time": 1,
            "self_id": 10000,
            "post_type": "message",
            "sub_type": "friend",
            "user_id": 12345,
            "message_type": "private",
            "message_id": 1,
            "message": [],
            "original_message": [],
            "raw_message": "",
            "font": 0,
            "sender": {"user_id": 12345, "nickname": "user"},
        }
    )

    asyncio.run(dependent(bot=bot, event=event, state={}))

    assert captured == {
        "user": UserRef("QQClient", "12345"),
        "scene": SceneRef("QQClient", SceneKind.PRIVATE, "12345"),
    }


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
