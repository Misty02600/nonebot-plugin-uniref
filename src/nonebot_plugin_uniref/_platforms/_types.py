from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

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


@dataclass(frozen=True, slots=True)
class _IdentityPolicy:
    user_namespace: Callable[[SceneType], str]
    scene_namespace: Callable[[SceneType], str]


@dataclass(frozen=True, slots=True)
class _TargetRoute:
    adapter_name: str
    target_scope: str
    channel: bool
    private: bool
    selector: Callable[[Target, Bot], Awaitable[bool]]
    parent_id: str = ""
