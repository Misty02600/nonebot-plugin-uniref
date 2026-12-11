import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from nonebot.adapters.feishu.event import GroupMessageEvent, PrivateMessageEvent
from nonebot.exception import ActionFailed, SkippedException
from nonebot_plugin_uninfo import (
    Scene,
    SceneType,
    Session,
    SupportAdapter,
    SupportScope,
    User,
)
from nonebot_plugin_uninfo.adapters.feishu.main import fetcher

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


def _event(
    event_type: type[GroupMessageEvent] | type[PrivateMessageEvent],
    *,
    app_id: str = "cli_app_1",
    open_id: str = "ou_user_1",
    chat_id: str = "oc_chat_1",
) -> GroupMessageEvent | PrivateMessageEvent:
    chat_type = "group" if issubclass(event_type, GroupMessageEvent) else "p2p"
    return event_type.model_validate(
        {
            "schema": "2.0",
            "header": {
                "event_id": "evt-1",
                "event_type": "im.message.receive_v1",
                "create_time": "1720000000000",
                "token": "token",
                "app_id": app_id,
                "tenant_key": "tenant",
            },
            "event": {
                "sender": {
                    "sender_id": {
                        "union_id": "on_union_1",
                        "user_id": "user_1",
                        "open_id": open_id,
                    },
                    "sender_type": "user",
                    "tenant_key": "tenant",
                },
                "message": {
                    "message_id": "om_1",
                    "create_time": "1720000000000",
                    "chat_id": chat_id,
                    "chat_type": chat_type,
                    "message_type": "text",
                    "content": '{"text":"hello"}',
                },
            },
        }
    )


_UNSET = object()


def _bot(
    app_id: str = "cli_app_1",
    *,
    is_lark: Any = False,
    api_base: Any = _UNSET,
) -> Any:
    async def call_api(*args: Any, **kwargs: Any) -> Any:
        raise ActionFailed("Feishu")

    config_kwargs: dict[str, Any] = {}
    if is_lark is not _UNSET:
        config_kwargs["is_lark"] = is_lark
    if api_base is not _UNSET:
        config_kwargs["api_base"] = api_base
    return SimpleNamespace(
        self_id=app_id,
        adapter=SimpleNamespace(get_name=lambda: "Feishu"),
        bot_config=SimpleNamespace(**config_kwargs),
        call_api=call_api,
    )


def _fetch_session(bot: Any, event: GroupMessageEvent | PrivateMessageEvent):
    fetcher.clean()
    try:
        return asyncio.run(fetcher.fetch(bot, event))
    finally:
        fetcher.clean()


@pytest.mark.parametrize(
    ("is_lark", "product", "api_base"),
    [
        (False, "Feishu", _UNSET),
        (False, "Feishu", None),
        (True, "Lark", _UNSET),
        (True, "Lark", None),
    ],
)
def test_feishu_and_lark_group_event_uses_app_local_open_id_and_app_independent_chat_id(
    is_lark: bool,
    product: str,
    api_base: Any,
) -> None:
    bot = _bot(is_lark=is_lark, api_base=api_base)
    event = _event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    assert session.scene.type == SceneType.GROUP
    user_ref = get_user_ref(bot, session, event)
    scene_ref = get_scene_ref(bot, session, event)
    assert user_ref == UserRef(
        namespace=f"{product}:cli_app_1",
        id="ou_user_1",
    )
    assert scene_ref == SceneRef(
        namespace=product,
        type=SceneKind.GROUP,
        id="oc_chat_1",
    )
    assert get_user_ref(bot, session) == user_ref
    assert get_scene_ref(bot, session) == scene_ref

    context = _get_ref_context(bot, session, event)
    assert context.parent_scene_ref is None
    assert context.build_user_ref("ou_mentioned") == UserRef(
        namespace=f"{product}:cli_app_1",
        id="ou_mentioned",
    )
    assert context.build_scene_ref("oc_other") == SceneRef(
        namespace=product,
        type=SceneKind.GROUP,
        id="oc_other",
    )


@pytest.mark.parametrize(
    ("is_lark", "product"),
    [
        (False, "Feishu"),
        (True, "Lark"),
    ],
)
def test_feishu_and_lark_private_event_uses_open_id_for_user_and_scene(
    is_lark: bool,
    product: str,
) -> None:
    app_id = "cli:app_1"
    bot = _bot(app_id, is_lark=is_lark)
    event = _event(PrivateMessageEvent, app_id=app_id)
    session = _fetch_session(bot, event)

    assert session is not None
    assert session.scene.type == SceneType.PRIVATE
    user_ref = get_user_ref(bot, session, event)
    scene_ref = get_scene_ref(bot, session, event)
    assert user_ref == UserRef(
        namespace=f"{product}:cli:app_1",
        id="ou_user_1",
    )
    assert scene_ref == SceneRef(
        namespace=f"{product}:cli:app_1",
        type=SceneKind.PRIVATE,
        id="ou_user_1",
    )
    assert get_user_ref(bot, session) == user_ref
    assert get_scene_ref(bot, session) == scene_ref

    context = _get_ref_context(bot, session, event)
    assert context.parent_scene_ref is None
    assert context.build_user_ref("ou_other") == UserRef(
        namespace=f"{product}:cli:app_1",
        id="ou_other",
    )
    assert context.build_scene_ref("ou_other") == SceneRef(
        namespace=f"{product}:cli:app_1",
        type=SceneKind.PRIVATE,
        id="ou_other",
    )


def test_feishu_and_lark_isolate_identical_ids() -> None:
    feishu_bot = _bot("cli_app_1", is_lark=False)
    lark_bot = _bot("cli_app_1", is_lark=True)

    group_event = _event(GroupMessageEvent)
    feishu_group_session = _fetch_session(feishu_bot, group_event)
    lark_group_session = _fetch_session(lark_bot, group_event)
    assert feishu_group_session is not None
    assert lark_group_session is not None
    assert get_user_ref(feishu_bot, feishu_group_session, group_event) != get_user_ref(
        lark_bot, lark_group_session, group_event
    )
    assert get_scene_ref(
        feishu_bot, feishu_group_session, group_event
    ) != get_scene_ref(lark_bot, lark_group_session, group_event)

    private_event = _event(PrivateMessageEvent)
    feishu_private_session = _fetch_session(feishu_bot, private_event)
    lark_private_session = _fetch_session(lark_bot, private_event)
    assert feishu_private_session is not None
    assert lark_private_session is not None
    assert get_user_ref(
        feishu_bot, feishu_private_session, private_event
    ) != get_user_ref(lark_bot, lark_private_session, private_event)
    assert get_scene_ref(
        feishu_bot, feishu_private_session, private_event
    ) != get_scene_ref(lark_bot, lark_private_session, private_event)


@pytest.mark.parametrize("is_lark", [False, True])
def test_feishu_and_lark_event_app_id_must_match_bot(is_lark: bool) -> None:
    bot = _bot("cli_app_2", is_lark=is_lark)
    event = _event(GroupMessageEvent, app_id="cli_app_1")
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(ValueError, match="event AppID"):
        get_scene_ref(bot, session, event)
    with pytest.raises(ValueError, match="event AppID"):
        get_parent_scene_ref(bot, session, event)
    with pytest.raises(ValueError, match="event AppID"):
        _event_ref_context(bot, session, event)


def test_feishu_parent_scene_ref_rejects_conflicting_event_facts() -> None:
    bot = _bot("cli_app_1")
    private_session = _fetch_session(bot, _event(PrivateMessageEvent))
    group_event = _event(GroupMessageEvent)

    assert private_session is not None
    assert private_session.scene.parent is None
    with pytest.raises(ValueError, match="event facts do not match"):
        get_parent_scene_ref(bot, private_session, group_event)
    with pytest.raises(ValueError, match="event facts do not match"):
        _event_ref_context(bot, private_session, group_event)


@pytest.mark.parametrize("is_lark", [False, True])
@pytest.mark.parametrize(
    ("scene_type", "scene_id", "parent"),
    [
        (SceneType.PRIVATE, "different_id", None),
        (
            SceneType.GROUP,
            "oc_chat_1",
            Scene(id="parent_1", type=SceneType.GUILD),
        ),
        (SceneType.GUILD, "guild_1", None),
        (
            SceneType.CHANNEL_TEXT,
            "channel_1",
            Scene(id="guild_1", type=SceneType.GUILD),
        ),
    ],
)
def test_feishu_and_lark_reject_unsupported_scene_shapes_without_event(
    is_lark: bool,
    scene_type: SceneType,
    scene_id: str,
    parent: Scene | None,
) -> None:
    bot = _bot("cli_app_1", is_lark=is_lark)
    session = Session(
        self_id="cli_app_1",
        adapter=SupportAdapter.feishu,
        scope=SupportScope.feishu,
        user=User(id="ou_user_1"),
        scene=Scene(id=scene_id, type=scene_type, parent=parent),
    )

    with pytest.raises(RefUnavailableError, match="unsupported Feishu scene shape"):
        get_user_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="unsupported Feishu scene shape"):
        get_scene_ref(bot, session)
    with pytest.raises(RefUnavailableError, match="unsupported Feishu scene shape"):
        get_parent_scene_ref(bot, session)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session)


@pytest.mark.parametrize("is_lark", [_UNSET, None, 0, 1, "false"])
def test_feishu_bot_with_missing_or_invalid_product_flag_is_rejected(
    is_lark: Any,
) -> None:
    bot = _bot(is_lark=is_lark)
    event = _event(PrivateMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="cannot verify"):
        get_user_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)


def test_feishu_bot_without_bot_config_is_rejected() -> None:
    bot = _bot()
    del bot.bot_config
    event = _event(PrivateMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="cannot verify"):
        get_user_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)


@pytest.mark.parametrize("is_lark", [False, True])
@pytest.mark.parametrize("api_base", ["https://open.example.com", ""])
def test_feishu_and_lark_custom_api_base_is_rejected(
    is_lark: bool,
    api_base: str,
) -> None:
    bot = _bot(is_lark=is_lark, api_base=api_base)
    event = _event(GroupMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="api_base"):
        get_user_ref(bot, session, event)
    with pytest.raises(RefUnavailableError, match="api_base"):
        get_scene_ref(bot, session)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)


def test_unsupported_feishu_event_skips_ref_context() -> None:
    class DerivedGroupMessageEvent(GroupMessageEvent):
        pass

    bot = _bot()
    event = _event(DerivedGroupMessageEvent)
    session = _fetch_session(bot, event)

    assert session is not None
    with pytest.raises(RefUnavailableError, match="unsupported Feishu event"):
        get_user_ref(bot, session, event)
    with pytest.raises(SkippedException):
        _event_ref_context(bot, session, event)
