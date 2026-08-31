from nonebot.plugin import PluginMetadata

from .alconna import ref_to_target as ref_to_target
from .codec import decode_ref as decode_ref
from .codec import encode_ref as encode_ref
from .exceptions import RefUnavailableError as RefUnavailableError
from .exceptions import TargetUnavailableError as TargetUnavailableError
from .params import EventSceneRef as EventSceneRef
from .params import EventUserRef as EventUserRef
from .params import RefContext as RefContext
from .params import get_scene_ref as get_scene_ref
from .params import get_user_ref as get_user_ref
from .refs import SceneKind as SceneKind
from .refs import SceneRef as SceneRef
from .refs import UserRef as UserRef

__all__ = [
    "EventSceneRef",
    "EventUserRef",
    "RefContext",
    "RefUnavailableError",
    "SceneKind",
    "SceneRef",
    "TargetUnavailableError",
    "UserRef",
    "decode_ref",
    "encode_ref",
    "get_scene_ref",
    "get_user_ref",
    "ref_to_target",
]

__plugin_meta__ = PluginMetadata(
    name="UniRef",
    description="跨平台用户与场景实体引用",
    usage="在事件处理函数中声明 user: EventUserRef 或 scene: EventSceneRef",
    type="library",
    supported_adapters={
        "~onebot.v11",
        "~milky",
        "~telegram",
        "~discord",
        "~qq",
        "~feishu",
    },
)
