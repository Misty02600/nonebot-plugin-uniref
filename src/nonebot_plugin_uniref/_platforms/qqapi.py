from __future__ import annotations

from dataclasses import dataclass
from importlib import import_module
from typing import TYPE_CHECKING, Any, Literal, TypeAlias, cast

from nonebot.adapters import Event
from nonebot_plugin_uninfo import SceneType, Session

from ..exceptions import RefUnavailableError
from ..refs import SceneKind, SceneRef, UserRef
from ._types import _IdentityPolicy, _TargetRoute, _validate_value

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target

_QQAPIUserDomain: TypeAlias = Literal[
    "c2c",
    "group",
    "guild",
]

_QQAPI_C2C_DOMAIN: Literal["c2c"] = "c2c"
_QQAPI_GROUP_DOMAIN: Literal["group"] = "group"
_QQAPI_GUILD_DOMAIN: Literal["guild"] = "guild"
_QQAPI_NAMESPACE_PREFIX = "QQAPI"


@dataclass(frozen=True, slots=True)
class _QQAPIEventFacts:
    user_id: str
    user_domain: _QQAPIUserDomain | None
    scene_id: str
    scene_type: SceneType
    parent_id: str | None = None
    application_id: str | None = None


def _build_qqapi_c2c_user_namespace(app_id: str) -> str:
    app_id = _validate_value(app_id, "QQAPI AppID")
    return f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_C2C_DOMAIN}:{app_id}"


def _build_qqapi_scene_namespace(app_id: str) -> str:
    app_id = _validate_value(app_id, "QQAPI AppID")
    return f"{_QQAPI_NAMESPACE_PREFIX}:{app_id}"


def _build_qqapi_member_namespace(app_id: str, group_openid: str) -> str:
    app_id = _validate_value(app_id, "QQAPI AppID")
    group_openid = _validate_value(group_openid, "QQAPI group_openid")
    if ":" in group_openid:
        raise RefUnavailableError(
            "QQAPI group_openid must not contain ':' in a group member identity "
            "namespace"
        )
    return f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_GROUP_DOMAIN}:{app_id}:{group_openid}"


def _build_qqapi_guild_user_namespace(app_id: str, guild_id: str) -> str:
    app_id = _validate_value(app_id, "QQAPI AppID")
    guild_id = _validate_value(guild_id, "QQAPI guild_id")
    if ":" in guild_id:
        raise RefUnavailableError(
            "QQAPI guild_id must not contain ':' in a guild user identity namespace"
        )
    return f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_GUILD_DOMAIN}:{app_id}:{guild_id}"


def _parse_qqapi_c2c_user_namespace(value: str) -> str:
    prefix = f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_C2C_DOMAIN}:"
    if not value.startswith(prefix):
        raise ValueError("unsupported QQAPI C2C user identity namespace")
    return _validate_value(value.removeprefix(prefix), "QQAPI AppID")


def _parse_qqapi_scene_namespace(value: str) -> str:
    prefix = f"{_QQAPI_NAMESPACE_PREFIX}:"
    if not value.startswith(prefix):
        raise ValueError("unsupported QQAPI scene identity namespace")
    return _validate_value(value.removeprefix(prefix), "QQAPI AppID")


def _parse_qqapi_member_namespace(value: str) -> tuple[str, str]:
    prefix = f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_GROUP_DOMAIN}:"
    if not value.startswith(prefix):
        raise ValueError("unsupported QQAPI group member identity namespace")
    app_id, separator, group_openid = value.removeprefix(prefix).rpartition(":")
    if not separator:
        raise ValueError("invalid QQAPI group member identity namespace")
    return (
        _validate_value(app_id, "QQAPI AppID"),
        _validate_value(group_openid, "QQAPI group_openid"),
    )


def _parse_qqapi_guild_user_namespace(value: str) -> tuple[str, str]:
    prefix = f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_GUILD_DOMAIN}:"
    if not value.startswith(prefix):
        raise ValueError("unsupported QQAPI guild user identity namespace")
    app_id, separator, guild_id = value.removeprefix(prefix).rpartition(":")
    if not separator:
        raise ValueError("invalid QQAPI guild user identity namespace")
    return (
        _validate_value(app_id, "QQAPI AppID"),
        _validate_value(guild_id, "QQAPI guild_id"),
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
    if ref.namespace != _QQAPI_NAMESPACE_PREFIX and not ref.namespace.startswith(
        f"{_QQAPI_NAMESPACE_PREFIX}:"
    ):
        return None

    if isinstance(ref, UserRef):
        if ref.namespace.startswith(
            f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_GROUP_DOMAIN}:"
        ):
            try:
                _parse_qqapi_member_namespace(ref.namespace)
            except ValueError as error:
                raise ValueError(
                    f"namespace {ref.namespace!r} is not a valid QQAPI user "
                    "identity namespace"
                ) from error
            raise ValueError(
                "QQAPI group member UserRef cannot be converted to a send target"
            )
        if ref.namespace.startswith(
            f"{_QQAPI_NAMESPACE_PREFIX}:{_QQAPI_GUILD_DOMAIN}:"
        ):
            try:
                app_id, parent_id = _parse_qqapi_guild_user_namespace(ref.namespace)
            except ValueError as error:
                raise ValueError(
                    f"namespace {ref.namespace!r} is not a valid QQAPI guild user "
                    "identity namespace"
                ) from error
            channel, private = True, True
        else:
            try:
                app_id = _parse_qqapi_c2c_user_namespace(ref.namespace)
            except ValueError as error:
                raise ValueError(
                    f"namespace {ref.namespace!r} is not a valid QQAPI user identity "
                    "namespace"
                ) from error
            parent_id = ""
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
        parent_id = ""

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
        target_scope=_QQAPI_NAMESPACE_PREFIX,
        channel=channel,
        private=private,
        selector=_qqapi_app_selector(app_id),
        parent_id=parent_id,
    )


def _resolve_qqapi_event_facts(event: Event | None) -> _QQAPIEventFacts | None:
    if event is None:
        return None

    try:
        event_module = import_module("nonebot.adapters.qq.event")
    except ModuleNotFoundError as error:
        if error.name and error.name.startswith("nonebot.adapters.qq"):
            return None
        raise

    AtMessageCreateEvent = event_module.AtMessageCreateEvent
    C2CMessageCreateEvent = event_module.C2CMessageCreateEvent
    GroupAtMessageCreateEvent = event_module.GroupAtMessageCreateEvent
    GroupMessageCreateEvent = event_module.GroupMessageCreateEvent
    InteractionCreateEvent = event_module.InteractionCreateEvent
    MessageCreateEvent = event_module.MessageCreateEvent
    if type(event) is C2CMessageCreateEvent:
        c2c_event = cast(Any, event)
        user_openid = _validate_value(
            c2c_event.author.user_openid,
            "QQAPI C2C user_openid",
        )
        return _QQAPIEventFacts(
            user_id=user_openid,
            user_domain=_QQAPI_C2C_DOMAIN,
            scene_id=user_openid,
            scene_type=SceneType.PRIVATE,
        )
    if type(event) in (GroupMessageCreateEvent, GroupAtMessageCreateEvent):
        group_event = cast(Any, event)
        return _QQAPIEventFacts(
            user_id=_validate_value(
                group_event.author.member_openid,
                "QQAPI group member_openid",
            ),
            user_domain=_QQAPI_GROUP_DOMAIN,
            scene_id=_validate_value(
                group_event.group_openid,
                "QQAPI group_openid",
            ),
            scene_type=SceneType.GROUP,
        )
    if type(event) in (MessageCreateEvent, AtMessageCreateEvent):
        channel_event = cast(Any, event)
        return _QQAPIEventFacts(
            user_id=_validate_value(
                channel_event.author.id,
                "QQAPI channel author.id",
            ),
            user_domain=_QQAPI_GUILD_DOMAIN,
            scene_id=_validate_value(
                channel_event.channel_id,
                "QQAPI channel_id",
            ),
            scene_type=SceneType.CHANNEL_TEXT,
            parent_id=_validate_value(
                channel_event.guild_id,
                "QQAPI guild_id",
            ),
        )
    if type(event) is InteractionCreateEvent:
        interaction = cast(Any, event)
        application_id = _validate_value(
            interaction.application_id,
            "QQAPI event application_id",
        )
        if interaction.chat_type == 2:
            user_openid = _validate_value(
                interaction.user_openid,
                "QQAPI interaction user_openid",
            )
            return _QQAPIEventFacts(
                user_id=user_openid,
                user_domain=_QQAPI_C2C_DOMAIN,
                scene_id=user_openid,
                scene_type=SceneType.PRIVATE,
                application_id=application_id,
            )
        if interaction.chat_type == 1:
            return _QQAPIEventFacts(
                user_id=_validate_value(
                    interaction.group_member_openid,
                    "QQAPI interaction group_member_openid",
                ),
                user_domain=_QQAPI_GROUP_DOMAIN,
                scene_id=_validate_value(
                    interaction.group_openid,
                    "QQAPI interaction group_openid",
                ),
                scene_type=SceneType.GROUP,
                application_id=application_id,
            )
        if interaction.chat_type == 0:
            if interaction.scene != "guild":
                raise RefUnavailableError(
                    "unsupported QQAPI channel interaction scene: "
                    f"{interaction.scene!r}"
                )
            return _QQAPIEventFacts(
                user_id=_validate_value(
                    interaction.data.resolved.user_id,
                    "QQAPI interaction resolved user_id",
                ),
                user_domain=_QQAPI_GUILD_DOMAIN,
                scene_id=_validate_value(
                    interaction.channel_id,
                    "QQAPI interaction channel_id",
                ),
                scene_type=SceneType.CHANNEL_TEXT,
                parent_id=_validate_value(
                    interaction.guild_id,
                    "QQAPI interaction guild_id",
                ),
                application_id=application_id,
            )
        raise RefUnavailableError(
            f"unsupported QQAPI interaction chat_type: {interaction.chat_type!r}"
        )
    return None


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


def _resolve_qqapi_user_namespace(
    app_id: str,
    session: Session,
    event: Event | None,
    event_facts: _QQAPIEventFacts | None,
    scene_type: SceneType,
) -> str:
    if event is not None:
        if event_facts is None:
            raise RefUnavailableError(
                f"unsupported QQAPI event for persistent identity: {type(event)!r}"
            )
        _validate_qqapi_event(app_id, session, event_facts, scene_type)
        if event_facts.user_domain == _QQAPI_GROUP_DOMAIN:
            return _build_qqapi_member_namespace(app_id, event_facts.scene_id)
        if event_facts.user_domain == _QQAPI_GUILD_DOMAIN:
            if event_facts.parent_id is None:
                raise RefUnavailableError(
                    "QQAPI guild user identity requires a guild_id"
                )
            return _build_qqapi_guild_user_namespace(
                app_id,
                event_facts.parent_id,
            )
        if event_facts.user_domain == _QQAPI_C2C_DOMAIN:
            return _build_qqapi_c2c_user_namespace(app_id)
        raise RefUnavailableError("QQAPI user identity for this event is not supported")

    if scene_type == SceneType.GROUP:
        if session.scene.parent is not None:
            raise RefUnavailableError(
                "QQAPI group member UserRef requires a parentless group scene"
            )
        return _build_qqapi_member_namespace(app_id, session.scene.id)
    if (
        scene_type != SceneType.PRIVATE
        or session.scene.parent is not None
        or session.scene.id != session.user.id
    ):
        raise RefUnavailableError(
            "QQAPI UserRef is only supported for a parentless C2C private scene "
            "whose scene and user IDs match"
        )
    return _build_qqapi_c2c_user_namespace(app_id)


def _resolve_qqapi_scene_namespace(
    app_id: str,
    session: Session,
    event: Event | None,
    event_facts: _QQAPIEventFacts | None,
    session_scene_type: SceneType,
) -> str:
    if event is not None:
        if event_facts is None:
            raise RefUnavailableError(
                f"unsupported QQAPI event for persistent identity: {type(event)!r}"
            )
        _validate_qqapi_event(app_id, session, event_facts, session_scene_type)
        return _build_qqapi_scene_namespace(app_id)
    if (
        session_scene_type == SceneType.PRIVATE
        and session.scene.parent is None
        and session.scene.id == session.user.id
    ):
        return _build_qqapi_scene_namespace(app_id)
    if session_scene_type == SceneType.GROUP and session.scene.parent is None:
        return _build_qqapi_scene_namespace(app_id)
    raise RefUnavailableError("unsupported QQAPI scene shape for persistent identity")


def _build_qqapi_identity_policy(
    bot: Bot,
    session: Session,
    event: Event | None,
) -> _IdentityPolicy:
    event_facts = _resolve_qqapi_event_facts(event)
    app_id = bot.self_id

    def user_namespace(scene_type: SceneType) -> str:
        return _resolve_qqapi_user_namespace(
            app_id,
            session,
            event,
            event_facts,
            scene_type,
        )

    def scene_namespace(scene_type: SceneType) -> str:
        return _resolve_qqapi_scene_namespace(
            app_id,
            session,
            event,
            event_facts,
            scene_type,
        )

    return _IdentityPolicy(user_namespace, scene_namespace)
