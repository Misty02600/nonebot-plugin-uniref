from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nonebot_plugin_uninfo import SceneType

from ..exceptions import RefUnavailableError
from ..refs import SceneKind

if TYPE_CHECKING:
    from nonebot.adapters import Bot
    from nonebot_plugin_alconna import Target

_SCENE_KINDS = {
    SceneType.PRIVATE: SceneKind.PRIVATE,
    SceneType.GROUP: SceneKind.GROUP,
    SceneType.GUILD: SceneKind.GUILD,
    SceneType.CHANNEL_TEXT: SceneKind.CHANNEL_TEXT,
    SceneType.CHANNEL_CATEGORY: SceneKind.CHANNEL_CATEGORY,
    SceneType.CHANNEL_VOICE: SceneKind.CHANNEL_VOICE,
}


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


def _resolve_scene_type(scene_type: SceneType) -> tuple[SceneType, SceneKind]:
    try:
        uninfo_scene_type = SceneType(scene_type)
        return uninfo_scene_type, _SCENE_KINDS[uninfo_scene_type]
    except (KeyError, ValueError) as error:
        raise RefUnavailableError(
            f"unsupported Uninfo scene type: {scene_type!r}"
        ) from error


@dataclass(frozen=True, slots=True)
class _IdentityPolicy:
    # 仅作用于当前 Session 场景；parent 场景不经过 policy。
    user_namespace: Callable[[], str]
    scene_namespace: Callable[[], str]


@dataclass(frozen=True, slots=True)
class _TargetRoute:
    adapter_name: str | None
    target_scope: str
    channel: bool
    private: bool
    selector: Callable[[Target, Bot], Awaitable[bool]] | None = None
    use_cache_selector: bool = True
    parent_id: str = ""
    target_id: str | None = None
    extra: Mapping[str, Any] | None = None
