from nonebot_plugin_uninfo import SceneType

from ..exceptions import RefUnavailableError

_TELEGRAM_NAMESPACE = "Telegram"


def _resolve_telegram_scene_namespace(scene_type: SceneType) -> str:
    if scene_type == SceneType.CHANNEL_TEXT:
        raise RefUnavailableError(
            "Telegram topic scene IDs are local to their parent chat and are not "
            "supported"
        )
    return _TELEGRAM_NAMESPACE
