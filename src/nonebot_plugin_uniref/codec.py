from urllib.parse import quote, unquote

from .refs import SceneKind, SceneRef, UserRef


def _encode_component(value: str) -> str:
    return quote(value, safe="", encoding="utf-8", errors="strict")


def _decode_component(value: str) -> str:
    try:
        decoded = unquote(value, encoding="utf-8", errors="strict")
        encoded = _encode_component(decoded)
    except (UnicodeDecodeError, UnicodeEncodeError) as error:
        raise ValueError("invalid UTF-8 in encoded Ref") from error
    if encoded != value:
        raise ValueError("Ref contains a non-canonical encoded component")
    return decoded


def encode_ref(ref: UserRef | SceneRef) -> str:
    if isinstance(ref, UserRef):
        parts = ("user", ref.namespace, ref.id)
    elif isinstance(ref, SceneRef):
        parts = ("scene", ref.namespace, ref.type.value, ref.id)
    else:
        raise TypeError(f"unsupported Ref type: {type(ref).__name__}")
    return ":".join((parts[0], *map(_encode_component, parts[1:])))


def decode_ref(value: str) -> UserRef | SceneRef:
    if not isinstance(value, str):
        raise TypeError("encoded Ref must be a string")

    kind, *components = value.split(":")
    if kind == "user":
        if len(components) != 2:
            raise ValueError("invalid field count for 'user' Ref")
        namespace, user_id = components
        return UserRef(
            namespace=_decode_component(namespace), id=_decode_component(user_id)
        )
    if kind == "scene":
        if len(components) != 3:
            raise ValueError("invalid field count for 'scene' Ref")
        namespace, scene_type, scene_id = components
        decoded_scene_type = _decode_component(scene_type)
        try:
            scene_kind = SceneKind(decoded_scene_type)
        except ValueError as error:
            raise ValueError(f"unknown scene kind: {decoded_scene_type!r}") from error
        return SceneRef(
            namespace=_decode_component(namespace),
            type=scene_kind,
            id=_decode_component(scene_id),
        )
    raise ValueError(f"unknown UniRef kind: {kind!r}")
