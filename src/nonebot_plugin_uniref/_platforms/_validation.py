from ..refs import SceneKind, SceneRef, UserRef
from ._types import _parse_canonical_integer
from .telegram import (
    _TELEGRAM_NAMESPACE,
    _parse_telegram_thread_id,
    _parse_telegram_topic_namespace,
)


def _validate_known_ref_id(ref: UserRef | SceneRef) -> None:
    """校验已知平台 ID family 的本地格式，不查询实体是否存在。"""
    name = f"{ref.namespace} {type(ref).__name__} id"
    if ref.namespace in {"QQClient", "Discord"}:
        _parse_canonical_integer(ref.id, name, positive=True)
        return

    if ref.namespace.startswith(f"{_TELEGRAM_NAMESPACE}:"):
        if not isinstance(ref, SceneRef) or ref.type is not SceneKind.CHANNEL_TEXT:
            raise ValueError(
                "Telegram topic namespace requires a channel_text SceneRef"
            )
        _parse_telegram_topic_namespace(ref.namespace)
        _parse_telegram_thread_id(ref.id)
        return

    if ref.namespace != _TELEGRAM_NAMESPACE:
        return

    if isinstance(ref, UserRef) or ref.type is SceneKind.PRIVATE:
        _parse_canonical_integer(ref.id, name, positive=True)
        return

    number = _parse_canonical_integer(ref.id, name, positive=False)
    if ref.type is SceneKind.GROUP and number >= 0:
        raise ValueError(f"{name} must be a negative canonical decimal integer")
