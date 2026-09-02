from nonebot_plugin_alconna import SerializeFailed


class RefUnavailableError(ValueError):
    """当前一致的上下文无法提供请求的稳定 Ref。"""


class TargetUnavailableError(SerializeFailed):
    """引用无法转换为当前支持的 Alconna 发送目标。"""
