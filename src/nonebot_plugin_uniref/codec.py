from urllib.parse import quote, unquote

from .refs import SceneRef, UserRef


def _encode_component(value: str) -> str:
    return quote(value, safe="", encoding="utf-8", errors="strict")


def _decode_component(value: str) -> str:
    try:
        decoded = unquote(value, encoding="utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise ValueError("invalid UTF-8 in encoded Ref") from error
    if _encode_component(decoded) != value:
        raise ValueError("Ref contains a non-canonical encoded component")
    return decoded


def encode_ref(ref: UserRef | SceneRef) -> str:
    if isinstance(ref, UserRef):
        parts = ("user", ref.namespace, ref.id)
    elif isinstance(ref, SceneRef):
        parts = ("scene", ref.namespace, ref.type, ref.id)
    else:
        raise TypeError(f"unsupported Ref type: {type(ref).__name__}")
    return ":".join((parts[0], *map(_encode_component, parts[1:])))


def decode_ref(value: str) -> UserRef | SceneRef:
    if not isinstance(value, str):
        raise TypeError("encoded Ref must be a string")

    parts = value.split(":")
    match parts:
        case ["user", namespace, user_id]:
            return UserRef(
                namespace=_decode_component(namespace), id=_decode_component(user_id)
            )
        case ["scene", namespace, scene_type, scene_id]:
            return SceneRef(
                namespace=_decode_component(namespace),
                type=_decode_component(scene_type),
                id=_decode_component(scene_id),
            )
        case [kind, *_] if kind in {"user", "scene"}:
            raise ValueError(f"invalid field count for {kind!r} Ref")
        case [kind, *_]:
            raise ValueError(f"unknown UniRef kind: {kind!r}")
    raise ValueError("invalid encoded Ref")
