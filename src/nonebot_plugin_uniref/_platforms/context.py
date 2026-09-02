from collections.abc import Callable
from dataclasses import dataclass

from nonebot.adapters import Bot, Event
from nonebot_plugin_uninfo import SceneType, Session, SupportAdapter, SupportScope

from ..exceptions import RefUnavailableError
from ..refs import SceneKind, SceneRef, UserRef
from ._types import _IdentityPolicy, _validate_value
from ._validation import _validate_known_ref_id
from .feishu import _build_feishu_identity_policy
from .qqapi import _build_qqapi_identity_policy
from .telegram import (
    _TELEGRAM_NAMESPACE,
    _resolve_telegram_scene_namespace,
)

_SCENE_KINDS = {
    SceneType.PRIVATE: SceneKind.PRIVATE,
    SceneType.GROUP: SceneKind.GROUP,
    SceneType.GUILD: SceneKind.GUILD,
    SceneType.CHANNEL_TEXT: SceneKind.CHANNEL_TEXT,
    SceneType.CHANNEL_CATEGORY: SceneKind.CHANNEL_CATEGORY,
    SceneType.CHANNEL_VOICE: SceneKind.CHANNEL_VOICE,
}


@dataclass(frozen=True, slots=True)
class _IdentitySourceRule:
    namespace: str
    event_module_prefix: str
    policy_factory: Callable[[Bot, Session, Event | None], _IdentityPolicy] | None = (
        None
    )
    scene_namespace_resolver: Callable[[Session, SceneType], str] | None = None


# Adapter 只证明输入来源；namespace 才定义持久化身份的相等域。
_VERIFIED_IDENTITY_SOURCES = {
    ("OneBot V11", "QQClient"): _IdentitySourceRule(
        "QQClient",
        "nonebot.adapters.onebot.v11",
    ),
    ("Milky", "QQClient"): _IdentitySourceRule(
        "QQClient",
        "nonebot.adapters.milky",
    ),
    ("Telegram", _TELEGRAM_NAMESPACE): _IdentitySourceRule(
        _TELEGRAM_NAMESPACE,
        "nonebot.adapters.telegram",
        scene_namespace_resolver=_resolve_telegram_scene_namespace,
    ),
    ("Discord", "Discord"): _IdentitySourceRule(
        "Discord",
        "nonebot.adapters.discord",
    ),
    ("QQ", "QQAPI"): _IdentitySourceRule(
        "QQAPI",
        "nonebot.adapters.qq",
        _build_qqapi_identity_policy,
    ),
    ("Feishu", "Feishu"): _IdentitySourceRule(
        "Feishu",
        "nonebot.adapters.feishu",
        _build_feishu_identity_policy,
    ),
}


def _validate_source(bot: Bot, session: Session) -> _IdentitySourceRule:
    """验证 Bot 与 Uninfo 会话是否来自受支持的同一身份来源。

    Args:
        bot: 产生当前事件的 Bot。
        session: Uninfo 提取的当前会话。

    Returns:
        已验证来源的 namespace、Event 来源与可选平台策略。

    Raises:
        RefUnavailableError: Adapter 与 scope 组合尚未验证。
        ValueError: Bot 与会话不匹配。
        TypeError: 来源字段不是字符串。
    """
    bot_self_id = _validate_value(bot.self_id, "Bot self_id")
    session_self_id = _validate_value(
        session.self_id,
        "Uninfo session self_id",
    )
    adapter = _validate_value(
        session.adapter.value
        if isinstance(session.adapter, SupportAdapter)
        else session.adapter,
        "Uninfo session adapter",
    )
    bot_adapter = _validate_value(bot.adapter.get_name(), "Bot adapter name")
    if bot_adapter != adapter:
        raise ValueError("Bot adapter does not match the Uninfo session")

    upstream_scope = _validate_value(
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
    return rule


def _validate_event_source(event: Event | None, source: _IdentitySourceRule) -> None:
    if event is None:
        return
    prefix = source.event_module_prefix
    # Adapter event subclasses may be declared in consumer modules, so inspect the MRO.
    if any(
        cls.__module__ == prefix or cls.__module__.startswith(f"{prefix}.")
        for cls in type(event).__mro__
    ):
        return
    raise ValueError("Event does not match the Bot and Uninfo session source")


def _resolve_scene_type(scene_type: SceneType) -> tuple[SceneType, SceneKind]:
    try:
        uninfo_scene_type = SceneType(scene_type)
        return uninfo_scene_type, _SCENE_KINDS[uninfo_scene_type]
    except (KeyError, ValueError) as error:
        raise RefUnavailableError(
            f"unsupported Uninfo scene type: {scene_type!r}"
        ) from error


@dataclass(frozen=True, slots=True)
class _RefContext:
    """提供当前事件的 Ref，并规范化同一身份 family 中的局部 ID。"""

    _source: _IdentitySourceRule
    _session: Session
    _policy: _IdentityPolicy | None

    @property
    def user_ref(self) -> UserRef:
        """当前 Uninfo Session 主用户的 Ref。"""
        return self.build_user_ref(self._session.user.id)

    @property
    def scene_ref(self) -> SceneRef:
        """当前 Uninfo Session 场景的 Ref。"""
        return self.build_scene_ref(self._session.scene.id)

    @property
    def parent_scene_ref(self) -> SceneRef | None:
        """当前场景直接 parent 的 Ref。

        Returns:
            当前场景的直接 parent Ref；没有 parent 时返回 ``None``。

        Raises:
            RefUnavailableError: parent 存在，但当前上下文或其类型不足以形成稳定 Ref。
            ValueError: 当前场景或 parent 的身份字段无效。
            TypeError: 当前场景或 parent 的身份字段类型无效。
        """
        parent = self._session.scene.parent
        if parent is None:
            return None

        parent_scene_type, parent_type = _resolve_scene_type(parent.type)
        if self._source.scene_namespace_resolver is None:
            current = self.scene_ref
            namespace, parent_id = current.namespace, parent.id
        else:
            namespace = self._source.scene_namespace_resolver(
                self._session,
                parent_scene_type,
            )
            parent_id = parent.id
        ref = SceneRef(namespace=namespace, type=parent_type, id=parent_id)
        _validate_known_ref_id(ref)
        return ref

    def build_user_ref(self, user_id: str) -> UserRef:
        """在当前用户 ID family 中构造 Ref。

        平台规则会把 ``user_id`` 放入当前 ID 的有效范围。调用方仍负责保证它
        确实来自当前 family；本方法不验证对应实体是否存在。
        """
        if self._policy is None:
            namespace = self._source.namespace
        else:
            scene_type, _ = _resolve_scene_type(self._session.scene.type)
            namespace = self._policy.user_namespace(scene_type)

        ref = UserRef(namespace=namespace, id=user_id)
        _validate_known_ref_id(ref)
        return ref

    def build_scene_ref(self, scene_id: str) -> SceneRef:
        """在当前场景 ID family 与类型中构造 Ref。"""
        scene_type, ref_scene_type = _resolve_scene_type(self._session.scene.type)
        if self._source.scene_namespace_resolver is not None:
            namespace = self._source.scene_namespace_resolver(
                self._session,
                scene_type,
            )
        elif self._policy is not None:
            namespace = self._policy.scene_namespace(scene_type)
        else:
            namespace = self._source.namespace

        ref = SceneRef(namespace=namespace, type=ref_scene_type, id=scene_id)
        _validate_known_ref_id(ref)
        return ref


def _get_ref_context(
    bot: Bot,
    session: Session,
    event: Event | None = None,
) -> _RefContext:
    source = _validate_source(bot, session)
    _validate_event_source(event, source)
    policy = (
        source.policy_factory(bot, session, event)
        if source.policy_factory is not None
        else None
    )
    return _RefContext(source, session, policy)
