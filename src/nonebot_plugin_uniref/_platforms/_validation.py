from ..refs import SceneKind, SceneRef, UserRef
from ._types import _parse_canonical_integer
from .telegram import _parse_telegram_topic_id


def _validate_known_ref_id(ref: UserRef | SceneRef) -> None:
    """校验已知平台 ID family 的本地格式，不查询实体是否存在。"""
    name = f"{ref.namespace} {type(ref).__name__} id"
    if ref.namespace in {"QQClient", "Discord"}:
        _parse_canonical_integer(ref.id, name, positive=True)
        return

    if ref.namespace != "Telegram":
        return
    if isinstance(ref, SceneRef) and ref.type is SceneKind.CHANNEL_TEXT:
        _parse_telegram_topic_id(ref.id)
        return

    if isinstance(ref, UserRef) or ref.type is SceneKind.PRIVATE:
        _parse_canonical_integer(ref.id, name, positive=True)
        return

    number = _parse_canonical_integer(ref.id, name, positive=False)
    if ref.type is SceneKind.GROUP and number >= 0:
        raise ValueError(f"{name} must be a negative canonical decimal integer")
