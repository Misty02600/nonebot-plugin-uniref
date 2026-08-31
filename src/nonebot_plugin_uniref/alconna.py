from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from nonebot_plugin_alconna import (
    SupportAdapter,
    SupportScope,
    Target,
)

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


def _validate_bot(bot: Bot | None, adapter_names: frozenset[str]) -> None:
    if bot is None:
        return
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


def ref_to_target(
    ref: UserRef | SceneRef,
    *,
    bot: Bot | None = None,
) -> Target:
    """把稳定实体引用转换为 Alconna 发送目标。

    转换只使用 Ref 与可选 Bot 中已经存在的信息，不查询平台或数据库。App-local
    identity namespace 会在自动选择 Bot 时约束其中记录的 AppID。返回 Target 表示
    运行时发送目标，但不保证 Bot 当前在线、具有权限或能够触达目标。

    Args:
        ref: 需要转换的用户或场景引用。
        bot: 可选的执行 Bot；提供时会验证 identity authority，并将返回的
            Target 严格绑定到同一逻辑 Bot。

    Returns:
        与 Ref 对应的 Alconna Target。

    Note:
        QQClient Ref 不绑定产生它的 Adapter；未传 bot 时会同时校验 QQClient
        scope 与当前已验证的 Adapter，多个兼容 Bot 同时在线时不保证选中哪一个。
        QQAPI 与飞书 open_id 的自动 Bot 选择及这里传入的 bot 会校验 AppID。
        显式 bot 只绑定其 Adapter、self_id 与现有 platform 条件，不要求该
        Bot 当前在线；同一账号重连后仍可被选择，但不会回退到其他账号。
        调用方之后若直接向
        ``Target.send(..., bot=...)`` 传入另一个 Bot，Alconna 会把它当作显式
        override 并跳过 Target selector；该用法不受本函数的 authority 校验保护。
        Target 的 dump/load 也不保存 selector，应持久化 Ref 并在使用时重新转换。
        Target 的 equality/hash 同样不比较 selector；App-qualified 地址相等性必须比较 Ref。

    Raises:
        TypeError: ref 不是受支持的引用类型。
        TargetUnavailableError: namespace、场景类型或 Bot 无法形成受支持的发送目标。
    """
    if not isinstance(ref, (UserRef, SceneRef)):
        raise TypeError(f"unsupported ref: {ref!r}")

    platform_route = None
    try:
        _validate_known_ref_id(ref)
        for resolver in _PLATFORM_ROUTE_RESOLVERS:
            if (platform_route := resolver(ref, bot)) is not None:
                break
    except (TypeError, ValueError) as error:
        raise TargetUnavailableError(str(error)) from error

    target_options: dict[str, Any] = {}
    target_id = ref.id
    if platform_route is not None:
        channel = platform_route.channel
        private = platform_route.private
        parent_id = platform_route.parent_id
        target_adapter = platform_route.adapter_name
        target_scope = platform_route.target_scope
        target_options["selector"] = platform_route.selector
        if platform_route.target_id is not None:
            target_id = platform_route.target_id
        if platform_route.extra is not None:
            target_options["extra"] = dict(platform_route.extra)
    else:
        parent_id = ""
        try:
            adapter_names, scene_target_flags = _ROUTE_RULES[ref.namespace]
        except KeyError as error:
            raise TargetUnavailableError(
                f"namespace {ref.namespace!r} is not supported by the Alconna integration"
            ) from error
        _validate_bot(bot, adapter_names)
        target_scope = ref.namespace
        target_adapter = next(iter(adapter_names)) if len(adapter_names) == 1 else None
        if bot is not None:
            target_options["selector"] = _exact_bot_selector(
                bot.adapter.get_name(),
                bot.self_id,
            )
        elif target_adapter is None:
            target_options["selector"] = _verified_adapter_selector(adapter_names)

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

    return Target(
        target_id,
        parent_id,
        channel=channel,
        private=private,
        self_id=None,
        scope=SupportScope(target_scope),
        adapter=SupportAdapter(target_adapter) if target_adapter is not None else None,
        platform=getattr(bot, "platform", None),
        **target_options,
    )
