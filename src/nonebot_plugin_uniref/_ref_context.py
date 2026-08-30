from dataclasses import dataclass
from typing import Literal

from nonebot.adapters import Bot, Event
from nonebot_plugin_uninfo import SceneType, SupportAdapter, SupportScope, Uninfo

from ._platforms.feishu import (
    _FeishuEventFacts,
    _resolve_feishu_event_facts,
    _resolve_feishu_scene_namespace,
    _resolve_feishu_user_namespace,
    _validate_domestic_feishu_bot,
)
from ._platforms.qqapi import (
    _QQAPIEventFacts,
    _resolve_qqapi_event_facts,
    _resolve_qqapi_scene_namespace,
    _resolve_qqapi_user_namespace,
)
from .exceptions import RefUnavailableError
from .refs import SceneRef, UserRef

_SourceKind = Literal["plain", "qqapi", "feishu"]

_SCENE_TYPES = {
    SceneType.PRIVATE: "private",
    SceneType.GROUP: "group",
    SceneType.GUILD: "guild",
    SceneType.CHANNEL_TEXT: "channel_text",
    SceneType.CHANNEL_CATEGORY: "channel_category",
    SceneType.CHANNEL_VOICE: "channel_voice",
}

_TELEGRAM_NAMESPACE = "Telegram"

_VERIFIED_IDENTITY_SOURCES: dict[tuple[str, str], tuple[_SourceKind, str]] = {
    ("OneBot V11", "QQClient"): ("plain", "QQClient"),
    ("Milky", "QQClient"): ("plain", "QQClient"),
    ("Telegram", _TELEGRAM_NAMESPACE): ("plain", _TELEGRAM_NAMESPACE),
    ("Discord", "Discord"): ("plain", "Discord"),
    ("QQ", "QQAPI"): ("qqapi", "QQAPI"),
    ("Feishu", "Feishu"): ("feishu", "Feishu"),
}


@dataclass(frozen=True, slots=True)
class _ValidatedSource:
    namespace: str
    self_id: str
    kind: _SourceKind


def _validate_source_value(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value:
        raise ValueError(f"{name} must not be empty")
    return value


def _validate_source(bot: Bot, session: Uninfo) -> _ValidatedSource:
    """验证 Bot 与 Uninfo 会话是否来自受支持的同一身份来源。

    Args:
        bot: 产生当前事件的 Bot。
        session: Uninfo 提取的当前会话。

    Returns:
        已验证来源的 namespace、Bot self_id 与来源规则种类。

    Raises:
        RefUnavailableError: Adapter 与 scope 组合尚未验证。
        ValueError: Bot 与会话不匹配。
        TypeError: 来源字段不是字符串。
    """
    bot_self_id = _validate_source_value(bot.self_id, "Bot self_id")
    session_self_id = _validate_source_value(
        session.self_id,
        "Uninfo session self_id",
    )
    adapter = _validate_source_value(
        session.adapter.value
        if isinstance(session.adapter, SupportAdapter)
        else session.adapter,
        "Uninfo session adapter",
    )
    bot_adapter = _validate_source_value(bot.adapter.get_name(), "Bot adapter name")
    if bot_adapter != adapter:
        raise ValueError("Bot adapter does not match the Uninfo session")

    upstream_scope = _validate_source_value(
        session.scope.value
        if isinstance(session.scope, SupportScope)
        else session.scope,
        "Uninfo session scope",
    )

    if bot_self_id != session_self_id:
        raise ValueError("Bot does not match the Uninfo session")

    rule = _VERIFIED_IDENTITY_SOURCES.get((adapter, upstream_scope))
    if rule is None:
        raise RefUnavailableError(
            f"Uninfo adapter/scope pair ({adapter!r}, {upstream_scope!r}) has not been "
            "verified for persistent identity"
        )
    kind, canonical_namespace = rule

    return _ValidatedSource(
        namespace=canonical_namespace,
        self_id=bot_self_id,
        kind=kind,
    )


def _resolve_scene_type(scene_type: SceneType) -> tuple[SceneType, str]:
    try:
        uninfo_scene_type = SceneType(scene_type)
        return uninfo_scene_type, _SCENE_TYPES[uninfo_scene_type]
    except (KeyError, ValueError) as error:
        raise RefUnavailableError(
            f"unsupported Uninfo scene type: {scene_type!r}"
        ) from error


@dataclass(frozen=True, slots=True)
class _RefContext:
    """把已知 ID 限定到当前已验证的身份 namespace。"""

    _source: _ValidatedSource
    _session: Uninfo
    _event: Event | None
    _qqapi_event_facts: _QQAPIEventFacts | None
    _feishu_event_facts: _FeishuEventFacts | None

    def user(self, user_id: str) -> UserRef:
        """在当前用户 ID family 中构造 Ref。

        调用方负责保证 ``user_id`` 确实来自当前 family；本方法只验证当前
        Bot、Session 与必要 Event 能否证明该 family。
        """
        if self._source.kind == "plain":
            return UserRef(namespace=self._source.namespace, id=user_id)

        scene_type, _ = _resolve_scene_type(self._session.scene.type)
        if self._source.kind == "qqapi":
            namespace = _resolve_qqapi_user_namespace(
                self._source.self_id,
                self._session,
                self._event,
                self._qqapi_event_facts,
                scene_type,
            )
        else:
            namespace = _resolve_feishu_user_namespace(
                self._source.self_id,
                self._session,
                self._event,
                self._feishu_event_facts,
                scene_type,
            )
        return UserRef(namespace=namespace, id=user_id)

    def scene(self, scene_id: str) -> SceneRef:
        """在当前场景 ID family 与类型中构造 Ref。"""
        scene_type, ref_scene_type = _resolve_scene_type(self._session.scene.type)
        if self._source.kind == "qqapi":
            namespace = _resolve_qqapi_scene_namespace(
                self._source.self_id,
                self._session,
                self._event,
                self._qqapi_event_facts,
                scene_type,
            )
        elif self._source.kind == "feishu":
            namespace = _resolve_feishu_scene_namespace(
                self._source.self_id,
                self._session,
                self._event,
                self._feishu_event_facts,
                scene_type,
            )
        else:
            namespace = self._source.namespace
            if (
                namespace == _TELEGRAM_NAMESPACE
                and scene_type == SceneType.CHANNEL_TEXT
            ):
                raise RefUnavailableError(
                    "Telegram topic scene IDs are local to their parent chat and are "
                    "not supported"
                )

        return SceneRef(namespace=namespace, type=ref_scene_type, id=scene_id)


def _get_ref_context(
    bot: Bot,
    session: Uninfo,
    event: Event | None = None,
) -> _RefContext:
    qqapi_event_facts = _resolve_qqapi_event_facts(event)
    feishu_event_facts = _resolve_feishu_event_facts(event)
    source = _validate_source(bot, session)
    if qqapi_event_facts is not None and source.kind != "qqapi":
        raise ValueError("QQ event does not match the Bot and Uninfo session source")
    if feishu_event_facts is not None and source.kind != "feishu":
        raise ValueError(
            "Feishu event does not match the Bot and Uninfo session source"
        )
    if source.kind == "feishu":
        _validate_domestic_feishu_bot(bot)
    return _RefContext(
        source,
        session,
        event,
        qqapi_event_facts,
        feishu_event_facts,
    )
