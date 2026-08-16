from importlib import import_module
from typing import TYPE_CHECKING, Any

from nonebot.plugin import PluginMetadata

from .codec import decode_ref as decode_ref
from .codec import encode_ref as encode_ref
from .refs import SceneRef as SceneRef
from .refs import UserRef as UserRef

if TYPE_CHECKING:
    from .alconna import TargetUnavailableError as TargetUnavailableError
    from .alconna import to_target as to_target
    from .params import EventSceneRef as EventSceneRef
    from .params import EventUserRef as EventUserRef
    from .params import get_scene_ref as get_scene_ref
    from .params import get_user_ref as get_user_ref

_INTEGRATION_EXPORTS = {
    "EventSceneRef": "params",
    "EventUserRef": "params",
    "TargetUnavailableError": "alconna",
    "get_scene_ref": "params",
    "get_user_ref": "params",
    "to_target": "alconna",
}

__all__ = [
    "EventSceneRef",
    "EventUserRef",
    "SceneRef",
    "TargetUnavailableError",
    "UserRef",
    "decode_ref",
    "encode_ref",
    "get_scene_ref",
    "get_user_ref",
    "to_target",
]

__plugin_meta__ = PluginMetadata(
    name="UniRef",
    description="可持久化、可比较、可序列化的跨平台用户与场景实体引用",
    usage="在事件处理函数中声明 user: EventUserRef 或 scene: EventSceneRef",
    type="library",
    supported_adapters={"~onebot.v11", "~telegram", "~discord"},
)


def __getattr__(name: str) -> Any:
    if module_name := _INTEGRATION_EXPORTS.get(name):
        module = import_module(f".{module_name}", __name__)
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
