from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from nonebot_plugin_alconna import (
    SupportAdapter,
    SupportScope,
    Target,
)

from ._platforms._types import _TargetRoute, _validate_value
from ._platforms._validation import _validate_known_ref_id
from ._platforms.feishu import _resolve_feishu_target_route
from ._platforms.qqapi import _resolve_qqapi_target_route
from ._platforms.telegram import _resolve_telegram_target_route
from .exceptions import TargetUnavailableError
from .refs import SceneKind, SceneRef, UserRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from nonebot.adapters import Bot


_PLATFORM_ROUTE_RESOLVERS: Final = (
    _resolve_qqapi_target_route,
    _resolve_feishu_target_route,
    _resolve_telegram_target_route,
)

# 简单平台用静态表即可；需要解析 authority 的平台由上面的 resolver 拥有规则。
# 每项为 (兼容 Adapter, {场景种类: Target 的 (channel, private)})。
_ROUTE_RULES: Final = {
    "QQClient": (
        frozenset({"OneBot V11", "Milky"}),
        {SceneKind.PRIVATE: (False, True), SceneKind.GROUP: (False, False)},
    ),
    "Telegram": (
        frozenset({"Telegram"}),
        {SceneKind.PRIVATE: (False, True), SceneKind.GROUP: (False, False)},
    ),
    "Discord": (
        frozenset({"Discord"}),
        {
            SceneKind.PRIVATE: (False, True),
            SceneKind.CHANNEL_TEXT: (True, False),
        },
    ),
}


def _validate_bot(bot: Bot, adapter_names: frozenset[str]) -> None:
    actual_adapter = bot.adapter.get_name()
    if actual_adapter not in adapter_names:
        expected = ", ".join(sorted(adapter_names))
        raise TargetUnavailableError(
            f"bot adapter {actual_adapter!r} cannot route a ref requiring "
            f"one of [{expected}]"
        )


def _verified_adapter_selector(
    adapter_names: frozenset[str],
) -> Callable[[Target, Bot], Awaitable[bool]]:
    async def selector(_: Target, candidate: Bot) -> bool:
        return candidate.adapter.get_name() in adapter_names

    return selector


def _exact_bot_selector(
    adapter_name: str,
    self_id: str,
) -> Callable[[Target, Bot], Awaitable[bool]]:
    async def selector(_: Target, candidate: Bot) -> bool:
        return (
            candidate.adapter.get_name() == adapter_name
            and candidate.self_id == self_id
        )

    return selector


def _resolve_static_route(ref: UserRef | SceneRef, bot: Bot | None) -> _TargetRoute:
    try:
        adapter_names, scene_target_flags = _ROUTE_RULES[ref.namespace]
    except KeyError as error:
        raise TargetUnavailableError(
            f"namespace {ref.namespace!r} is not supported by the Alconna integration"
        ) from error

    adapter_name = next(iter(adapter_names)) if len(adapter_names) == 1 else None
    selector = None
    if bot is not None:
        _validate_bot(bot, adapter_names)
        selector = _exact_bot_selector(bot.adapter.get_name(), bot.self_id)
    elif adapter_name is None:
        selector = _verified_adapter_selector(adapter_names)

    if isinstance(ref, UserRef):
        channel, private = False, True
    else:
        try:
            channel, private = scene_target_flags[ref.type]
        except KeyError as error:
            raise TargetUnavailableError(
                f"scene type {ref.type!r} in namespace {ref.namespace!r} is not a "
                "supported send target"
            ) from error

    # DiscordTargetFetcher 只缓存 Guild 频道，未指定 bot 的私聊目标不能走 _cache_selector。
    use_cache_selector = not (bot is None and ref.namespace == "Discord" and private)

    return _TargetRoute(
        adapter_name=adapter_name,
        target_scope=ref.namespace,
        channel=channel,
        private=private,
        selector=selector,
        use_cache_selector=use_cache_selector,
    )


def ref_to_target(
    ref: UserRef | SceneRef,
    *,
    bot: Bot | None = None,
) -> Target:
    """把稳定实体引用转换为 Alconna 发送目标。

    转换只使用 Ref 与可选 Bot 中已经存在的信息，不查询平台或数据库。返回的 Target
    表示运行时发送目标，但不保证 Bot 当前在线、具有权限或能够触达目标。

    Args:
        ref: 需要转换的用户或场景引用。
        bot: 可选的执行 Bot；提供时会验证 identity authority，并将返回的
            Target 严格绑定到同一逻辑 Bot。

    Returns:
        与 Ref 对应的 Alconna Target。

    Note:
        - QQAPI 与飞书 open_id 的自动 Bot 选择及显式 bot 都会校验 AppID。
        - QQClient Ref 不绑定产生它的 Adapter；未传 bot 时只匹配已验证的兼容
          Adapter，多个兼容 Bot 同时在线时不保证选中哪一个。
        - 显式 bot 只绑定其 Adapter、self_id 与现有 platform 条件，不要求该 Bot
          当前在线；同一账号重连后仍可被选择，但不会回退到其他账号。
        - 之后若向 ``Target.send(..., bot=...)`` 直接传入另一个 Bot，Alconna 会把它
          当作显式 override 并跳过 selector，不受本函数的 authority 校验保护。
        - Target 的 dump/load 不保存 selector，equality/hash 也不比较 selector；
          持久化或比较 App-qualified 地址时应使用 Ref，并在发送前重新转换。

    Raises:
        TypeError: ref 不是受支持的引用类型。
        TargetUnavailableError: namespace、场景类型或 Bot 无法形成受支持的发送目标。
    """
    if not isinstance(ref, (UserRef, SceneRef)):
        raise TypeError(f"unsupported ref: {ref!r}")

    route = None
    try:
        if bot is not None:
            _validate_value(bot.self_id, "Bot self_id")
        _validate_known_ref_id(ref)
        for resolver in _PLATFORM_ROUTE_RESOLVERS:
            if (route := resolver(ref, bot)) is not None:
                break
    except (TypeError, ValueError) as error:
        raise TargetUnavailableError(str(error)) from error
    if route is None:
        route = _resolve_static_route(ref, bot)

    # 未给 selector 时默认保留 Alconna 的 _cache_selector。
    target_options: dict[str, Any] = {}
    if route.selector is not None:
        target_options["selector"] = route.selector
    elif not route.use_cache_selector:
        target_options["selector"] = None

    # 真实 Adapter Bot 的未定义属性经 __getattr__ 返回 API 调用 partial，只保留非空字符串 platform。
    raw_platform = getattr(bot, "platform", None)
    platform = raw_platform if isinstance(raw_platform, str) and raw_platform else None

    # 绕过 Alconna SCOPES 对真实 Bot hasattr(bot, "platform") 与 Discord 私聊的误判，仅在 extra 保留 scope。
    extra = dict(route.extra) if route.extra is not None else {}
    extra["scope"] = SupportScope(route.target_scope)

    return Target(
        route.target_id if route.target_id is not None else ref.id,
        route.parent_id,
        channel=route.channel,
        private=route.private,
        self_id=None,
        scope=None,
        adapter=(
            SupportAdapter(route.adapter_name)
            if route.adapter_name is not None
            else None
        ),
        platform=platform,
        extra=extra,
        **target_options,
    )
