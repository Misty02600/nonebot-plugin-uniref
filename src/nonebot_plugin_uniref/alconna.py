from __future__ import annotations

from typing import TYPE_CHECKING, Final

from .refs import SceneRef, UserRef

if TYPE_CHECKING:
    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target


class TargetUnavailableError(ValueError):
    """引用无法转换为当前支持的 Alconna 发送目标。"""


_ROUTE_RULES: Final = {
    "QQClient": (
        "OneBot V11",
        {"private": (False, True), "group": (False, False)},
    ),
    "Telegram": (
        "Telegram",
        {"private": (False, True), "group": (False, False)},
    ),
    "Discord": (
        "Discord",
        {"private": (False, True), "channel_text": (True, False)},
    ),
}


def _validate_bot(bot: Bot | None, adapter_name: str) -> None:
    if bot is None:
        return
    actual_adapter = bot.adapter.get_name()
    if actual_adapter != adapter_name:
        raise TargetUnavailableError(
            f"bot adapter {actual_adapter!r} cannot route a ref requiring "
            f"{adapter_name!r}"
        )


def to_target(
    ref: UserRef | SceneRef,
    *,
    bot: Bot | None = None,
) -> Target:
    """把稳定实体引用转换为 Alconna 发送目标。

    转换只使用 Ref 与可选 Bot 中已经存在的信息，不查询平台或数据库。返回
    Target 表示稳定的发送地址，但不保证 Bot 当前在线、具有权限或能够触达目标。

    Args:
        ref: 需要转换的用户或场景引用。
        bot: 可选的执行 Bot；提供时会验证 Adapter 并把目标绑定到该 Bot。

    Returns:
        与 Ref 对应的 Alconna Target。

    Raises:
        TypeError: ref 不是受支持的引用类型。
        TargetUnavailableError: scope、场景类型或 Bot 无法形成受支持的发送目标。
        RuntimeError: 没有安装可选的 Alconna 集成依赖。
    """
    if not isinstance(ref, (UserRef, SceneRef)):
        raise TypeError(f"unsupported ref: {ref!r}")

    try:
        adapter_name, scene_target_flags = _ROUTE_RULES[ref.scope]
    except KeyError as error:
        raise TargetUnavailableError(
            f"scope {ref.scope!r} is not supported by the Alconna integration"
        ) from error
    _validate_bot(bot, adapter_name)

    if isinstance(ref, UserRef):
        channel, private = False, True
    else:
        try:
            channel, private = scene_target_flags[ref.type]
        except KeyError as error:
            raise TargetUnavailableError(
                f"scene type {ref.type!r} in scope {ref.scope!r} is not a "
                "supported send target"
            ) from error

    try:
        from nonebot_plugin_alconna import SupportAdapter, SupportScope, Target
    except ImportError as error:
        raise RuntimeError(
            "Install nonebot-plugin-uniref[alconna] to convert refs to targets"
        ) from error

    return Target(
        ref.id,
        channel=channel,
        private=private,
        self_id=bot.self_id if bot is not None else None,
        scope=SupportScope(ref.scope),
        adapter=SupportAdapter(adapter_name),
        platform=getattr(bot, "platform", None) if bot is not None else None,
    )
