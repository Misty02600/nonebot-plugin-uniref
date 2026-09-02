from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nonebot_plugin_uninfo import SceneType

if TYPE_CHECKING:
    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target


def _validate_value(value: object, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value:
        raise ValueError(f"{name} must not be empty")
    return value


def _parse_canonical_integer(value: str, name: str, *, positive: bool) -> int:
    value = _validate_value(value, name)
    try:
        number = int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be a canonical decimal integer") from error
    if str(number) != value or (number <= 0 if positive else number == 0):
        requirement = "a positive" if positive else "a non-zero"
        raise ValueError(f"{name} must be {requirement} canonical decimal integer")
    return number


@dataclass(frozen=True, slots=True)
class _IdentityPolicy:
    user_identity: Callable[[SceneType, str], tuple[str, str]]
    scene_identity: Callable[[SceneType, str], tuple[str, str]]


@dataclass(frozen=True, slots=True)
class _TargetRoute:
    adapter_name: str
    target_scope: str
    channel: bool
    private: bool
    selector: Callable[[Target, Bot], Awaitable[bool]]
    parent_id: str = ""
    target_id: str | None = None
    extra: Mapping[str, Any] | None = None
