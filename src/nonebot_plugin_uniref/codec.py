from urllib.parse import quote, unquote

from .refs import SceneRef, UserRef

_PREFIX = "uniref"
_VERSION = "v1"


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
        parts = (_PREFIX, _VERSION, "user", ref.scope, ref.id)
    elif isinstance(ref, SceneRef):
        parts = (_PREFIX, _VERSION, "scene", ref.scope, ref.type, ref.id)
    else:
        raise TypeError(f"unsupported Ref type: {type(ref).__name__}")
    return ":".join((*parts[:3], *map(_encode_component, parts[3:])))


def decode_ref(value: str) -> UserRef | SceneRef:
    if not isinstance(value, str):
        raise TypeError("encoded Ref must be a string")

    parts = value.split(":")
    if len(parts) < 3 or parts[0] != _PREFIX:
        raise ValueError("invalid UniRef prefix")
    if parts[1] != _VERSION:
        raise ValueError(f"unsupported UniRef version: {parts[1]!r}")

    match parts[2], parts[3:]:
        case "user", [scope, user_id]:
            return UserRef(
                scope=_decode_component(scope), id=_decode_component(user_id)
            )
        case "scene", [scope, scene_type, scene_id]:
            return SceneRef(
                scope=_decode_component(scope),
                type=_decode_component(scene_type),
                id=_decode_component(scene_id),
            )
        case "user" | "scene", _:
            raise ValueError(f"invalid field count for {parts[2]!r} Ref")
        case kind, _:
            raise ValueError(f"unknown UniRef kind: {kind!r}")
