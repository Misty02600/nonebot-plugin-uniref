from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, cast

from nonebot.adapters import Event
from nonebot_plugin_uninfo import SceneType, Session

from ..exceptions import RefUnavailableError
from ..refs import SceneKind, SceneRef, UserRef
from ._types import (
    _IdentityPolicy,
    _resolve_scene_type,
    _TargetRoute,
    _validate_value,
)

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target

_QQAPIScopedDomain: TypeAlias = Literal["group", "guild"]
_QQAPIUserDomain: TypeAlias = Literal["c2c", _QQAPIScopedDomain]

_QQAPI_C2C_DOMAIN: Literal["c2c"] = "c2c"
_QQAPI_GROUP_DOMAIN: Literal["group"] = "group"
_QQAPI_GUILD_DOMAIN: Literal["guild"] = "guild"
_QQAPI_NAMESPACE = "QQAPI"
# Scoped user namespace 中 authority 组件对应的字段名。
_QQAPI_AUTHORITY_NAMES: dict[_QQAPIScopedDomain, str] = {
    _QQAPI_GROUP_DOMAIN: "QQAPI group_openid",
    _QQAPI_GUILD_DOMAIN: "QQAPI guild_id",
}


@dataclass(frozen=True, slots=True)
class _QQAPIEventFacts:
    user_id: str
    user_domain: _QQAPIUserDomain
    scene_id: str
    scene_type: SceneType
    parent_id: str | None = None
    application_id: str | None = None


def _validate_qqapi_namespace_component(value: str, name: str) -> str:
    value = _validate_value(value, name)
    if ":" in value:
        raise RefUnavailableError(f"{name} must not contain ':' in a QQAPI namespace")
    return value


def _build_qqapi_c2c_user_namespace(app_id: str) -> str:
    app_id = _validate_qqapi_namespace_component(app_id, "QQAPI AppID")
    return f"{_QQAPI_NAMESPACE}:{app_id}:{_QQAPI_C2C_DOMAIN}"


def _build_qqapi_scene_namespace(app_id: str) -> str:
    app_id = _validate_qqapi_namespace_component(app_id, "QQAPI AppID")
    return f"{_QQAPI_NAMESPACE}:{app_id}"


def _build_qqapi_scoped_user_namespace(
    app_id: str,
    domain: _QQAPIScopedDomain,
    authority: str,
) -> str:
    app_id = _validate_qqapi_namespace_component(app_id, "QQAPI AppID")
    authority = _validate_qqapi_namespace_component(
        authority,
        _QQAPI_AUTHORITY_NAMES[domain],
    )
    return f"{_QQAPI_NAMESPACE}:{app_id}:{domain}:{authority}"


def _parse_qqapi_user_namespace(
    value: str,
) -> tuple[str, _QQAPIUserDomain, str | None]:
    prefix = f"{_QQAPI_NAMESPACE}:"
    if not value.startswith(prefix):
        raise ValueError("unsupported QQAPI user identity namespace")

    components = value.removeprefix(prefix).split(":")
    if len(components) == 2 and components[1] == _QQAPI_C2C_DOMAIN:
        return (
            _validate_value(components[0], "QQAPI AppID"),
            _QQAPI_C2C_DOMAIN,
            None,
        )
    if len(components) == 3 and components[1] in _QQAPI_AUTHORITY_NAMES:
        app_id, authority = components[0], components[2]
        domain = cast("_QQAPIScopedDomain", components[1])
        return (
            _validate_value(app_id, "QQAPI AppID"),
            domain,
            _validate_value(authority, _QQAPI_AUTHORITY_NAMES[domain]),
        )
    raise ValueError("unsupported QQAPI user identity namespace")


def _parse_qqapi_scene_namespace(value: str) -> str:
    prefix = f"{_QQAPI_NAMESPACE}:"
    if not value.startswith(prefix):
        raise ValueError("unsupported QQAPI scene identity namespace")
    return _validate_qqapi_namespace_component(
        value.removeprefix(prefix),
        "QQAPI AppID",
    )


def _qqapi_app_selector(
    app_id: str,
) -> Callable[[Target, Bot], Awaitable[bool]]:
    async def selector(_: Target, candidate: Bot) -> bool:
        return candidate.self_id == app_id

    return selector


def _resolve_qqapi_target_route(
    ref: UserRef | SceneRef,
    bot: Bot | None,
) -> _TargetRoute | None:
    if ref.namespace != _QQAPI_NAMESPACE and not ref.namespace.startswith(
        f"{_QQAPI_NAMESPACE}:"
    ):
        return None

    parent_id = ""
    target_id = None
    if isinstance(ref, UserRef):
        try:
            app_id, user_domain, authority = _parse_qqapi_user_namespace(ref.namespace)
        except ValueError as error:
            raise ValueError(
                f"namespace {ref.namespace!r} is not a valid QQAPI user identity"
            ) from error

        if user_domain == _QQAPI_GROUP_DOMAIN:
            raise ValueError(
                "QQAPI group member UserRef cannot be converted to a send target"
            )
        if user_domain == _QQAPI_GUILD_DOMAIN:
            if authority is None:
                raise ValueError("QQAPI guild namespace must contain a guild_id")
            parent_id, target_id = authority, ref.id
            channel, private = True, True
        else:
            channel, private = False, True
    else:
        try:
            app_id = _parse_qqapi_scene_namespace(ref.namespace)
        except ValueError as error:
            raise ValueError(
                f"namespace {ref.namespace!r} is not a valid QQAPI scene identity "
                "namespace"
            ) from error
        if ref.type is SceneKind.PRIVATE:
            channel, private = False, True
        elif ref.type is SceneKind.GROUP:
            channel, private = False, False
        elif ref.type is SceneKind.CHANNEL_TEXT:
            channel, private = True, False
        else:
            raise ValueError(
                f"scene type {ref.type!r} is not a supported QQAPI send target"
            )
    if bot is not None:
        actual_adapter = bot.adapter.get_name()
        if actual_adapter != "QQ":
            raise ValueError(
                f"bot adapter {actual_adapter!r} cannot route a ref requiring 'QQ'"
            )
        if bot.self_id != app_id:
            raise ValueError(
                f"bot self_id {bot.self_id!r} cannot route a QQAPI ref for "
                f"AppID {app_id!r}"
            )

    return _TargetRoute(
        adapter_name="QQ",
        target_scope=_QQAPI_NAMESPACE,
        channel=channel,
        private=private,
        selector=_qqapi_app_selector(app_id),
        parent_id=parent_id,
        target_id=target_id,
    )


def _resolve_qqapi_event_facts(event: Event) -> _QQAPIEventFacts:
    # 调用方已校验 Event 来自 QQ Adapter，可选依赖此时必然可导入。
    event_module = import_module("nonebot.adapters.qq.event")
    event_type = type(event)
    qq_event = cast(Any, event)
    if event_type is event_module.C2CMessageCreateEvent:
        user_openid = _validate_value(
            qq_event.author.user_openid,
            "QQAPI C2C user_openid",
        )
        return _QQAPIEventFacts(
            user_id=user_openid,
            user_domain=_QQAPI_C2C_DOMAIN,
            scene_id=user_openid,
            scene_type=SceneType.PRIVATE,
        )
    if event_type in (
        event_module.GroupMessageCreateEvent,
        event_module.GroupAtMessageCreateEvent,
    ):
        return _QQAPIEventFacts(
            user_id=_validate_value(
                qq_event.author.member_openid,
                "QQAPI group member_openid",
            ),
            user_domain=_QQAPI_GROUP_DOMAIN,
            scene_id=_validate_value(
                qq_event.group_openid,
                "QQAPI group_openid",
            ),
            scene_type=SceneType.GROUP,
        )
    if event_type in (
        event_module.MessageCreateEvent,
        event_module.AtMessageCreateEvent,
    ):
        return _QQAPIEventFacts(
            user_id=_validate_value(
                qq_event.author.id,
                "QQAPI channel author.id",
            ),
            user_domain=_QQAPI_GUILD_DOMAIN,
            scene_id=_validate_value(
                qq_event.channel_id,
                "QQAPI channel_id",
            ),
            scene_type=SceneType.CHANNEL_TEXT,
            parent_id=_validate_value(
                qq_event.guild_id,
                "QQAPI guild_id",
            ),
        )
    if event_type is event_module.InteractionCreateEvent:
        application_id = _validate_value(
            qq_event.application_id,
            "QQAPI event application_id",
        )
        if qq_event.chat_type == 2:
            user_openid = _validate_value(
                qq_event.user_openid,
                "QQAPI interaction user_openid",
            )
            return _QQAPIEventFacts(
                user_id=user_openid,
                user_domain=_QQAPI_C2C_DOMAIN,
                scene_id=user_openid,
                scene_type=SceneType.PRIVATE,
                application_id=application_id,
            )
        if qq_event.chat_type == 1:
            return _QQAPIEventFacts(
                user_id=_validate_value(
                    qq_event.group_member_openid,
                    "QQAPI interaction group_member_openid",
                ),
                user_domain=_QQAPI_GROUP_DOMAIN,
                scene_id=_validate_value(
                    qq_event.group_openid,
                    "QQAPI interaction group_openid",
                ),
                scene_type=SceneType.GROUP,
                application_id=application_id,
            )
        if qq_event.chat_type == 0:
            if qq_event.scene != "guild":
                raise RefUnavailableError(
                    f"unsupported QQAPI channel interaction scene: {qq_event.scene!r}"
                )
            return _QQAPIEventFacts(
                user_id=_validate_value(
                    qq_event.data.resolved.user_id,
                    "QQAPI interaction resolved user_id",
                ),
                user_domain=_QQAPI_GUILD_DOMAIN,
                scene_id=_validate_value(
                    qq_event.channel_id,
                    "QQAPI interaction channel_id",
                ),
                scene_type=SceneType.CHANNEL_TEXT,
                parent_id=_validate_value(
                    qq_event.guild_id,
                    "QQAPI interaction guild_id",
                ),
                application_id=application_id,
            )
        raise RefUnavailableError(
            f"unsupported QQAPI interaction chat_type: {qq_event.chat_type!r}"
        )
    raise RefUnavailableError(
        f"unsupported QQAPI event for persistent identity: {event_type!r}"
    )


def _validate_qqapi_event(
    app_id: str,
    session: Session,
    facts: _QQAPIEventFacts,
    scene_type: SceneType,
) -> None:
    if facts.application_id is not None and facts.application_id != app_id:
        raise ValueError("QQAPI event application_id does not match the current Bot")
    parent = session.scene.parent
    if facts.parent_id is None:
        parent_matches = parent is None
    else:
        parent_matches = (
            parent is not None
            and parent.id == facts.parent_id
            and parent.type == SceneType.GUILD
            and parent.parent is None
        )
    if (
        session.user.id != facts.user_id
        or session.scene.id != facts.scene_id
        or scene_type != facts.scene_type
        or not parent_matches
    ):
        raise ValueError("QQAPI event facts do not match the Uninfo session shape")


def _validate_qqapi_context(
    app_id: str,
    session: Session,
    event_facts: _QQAPIEventFacts | None,
    scene_type: SceneType,
) -> None:
    if event_facts is not None:
        _validate_qqapi_event(app_id, session, event_facts, scene_type)
        return
    if (
        scene_type not in (SceneType.PRIVATE, SceneType.GROUP)
        or session.scene.parent is not None
        or (scene_type == SceneType.PRIVATE and session.scene.id != session.user.id)
    ):
        raise RefUnavailableError(
            "unsupported QQAPI scene shape for persistent identity"
        )


def _resolve_qqapi_user_namespace(
    app_id: str,
    session: Session,
    event_facts: _QQAPIEventFacts | None,
    scene_type: SceneType,
) -> str:
    """按已通过 ``_validate_qqapi_context`` 的上下文选择用户 ID 域。"""
    if event_facts is None:
        if scene_type == SceneType.GROUP:
            return _build_qqapi_scoped_user_namespace(
                app_id,
                _QQAPI_GROUP_DOMAIN,
                session.scene.id,
            )
        return _build_qqapi_c2c_user_namespace(app_id)

    if event_facts.user_domain == _QQAPI_GROUP_DOMAIN:
        return _build_qqapi_scoped_user_namespace(
            app_id,
            _QQAPI_GROUP_DOMAIN,
            event_facts.scene_id,
        )
    if event_facts.user_domain == _QQAPI_GUILD_DOMAIN:
        if event_facts.parent_id is None:
            raise RefUnavailableError("QQAPI guild user identity requires a guild_id")
        return _build_qqapi_scoped_user_namespace(
            app_id,
            _QQAPI_GUILD_DOMAIN,
            event_facts.parent_id,
        )
    return _build_qqapi_c2c_user_namespace(app_id)


def _build_qqapi_identity_policy(
    bot: Bot,
    session: Session,
    event: Event | None,
) -> _IdentityPolicy:
    event_facts = _resolve_qqapi_event_facts(event) if event is not None else None
    scene_type, _ = _resolve_scene_type(session.scene.type)
    app_id = bot.self_id
    _validate_qqapi_context(app_id, session, event_facts, scene_type)

    def user_namespace() -> str:
        return _resolve_qqapi_user_namespace(app_id, session, event_facts, scene_type)

    def scene_namespace() -> str:
        return _build_qqapi_scene_namespace(app_id)

    return _IdentityPolicy(user_namespace, scene_namespace)
