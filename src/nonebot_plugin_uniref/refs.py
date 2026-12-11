from dataclasses import dataclass
from enum import StrEnum
from typing import Self
from urllib.parse import quote, unquote


def _validate_component(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value:
        raise ValueError(f"{name} must not be empty")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as error:
        raise ValueError(f"{name} must be valid UTF-8 text") from error


def _encode_component(value: str) -> str:
    """按 strict UTF-8 对单个 Ref 字段做全量百分号编码。"""
    return quote(value, safe="", encoding="utf-8", errors="strict")


def _decode_component(value: str) -> str:
    """按 strict UTF-8 解码单个 Ref 字段并校验其为唯一规范编码。"""
    try:
        decoded = unquote(value, encoding="utf-8", errors="strict")
        encoded = _encode_component(decoded)
    except (UnicodeDecodeError, UnicodeEncodeError) as error:
        raise ValueError("invalid UTF-8 in encoded Ref") from error
    if encoded != value:
        raise ValueError("Ref contains a non-canonical encoded component")
    return decoded


class SceneKind(StrEnum):
    PRIVATE = "private"
    GROUP = "group"
    GUILD = "guild"
    CHANNEL_TEXT = "channel_text"
    CHANNEL_CATEGORY = "channel_category"
    CHANNEL_VOICE = "channel_voice"


@dataclass(frozen=True, slots=True)
class UserRef:
    """用户实体引用。

    Attributes:
        namespace: 用户 ID 所属的身份命名空间。
        id: 用户在该命名空间内的单个规范 ID。
    """

    namespace: str
    id: str

    def __post_init__(self) -> None:
        _validate_component("namespace", self.namespace)
        _validate_component("id", self.id)

    def encode(self) -> str:
        """把用户引用编码为可持久化的规范字符串。

        格式为 ``user:<namespace>:<id>``，各字段按 strict UTF-8 百分号编码。
        """
        return f"user:{_encode_component(self.namespace)}:{_encode_component(self.id)}"

    @classmethod
    def decode(cls, value: str) -> Self:
        """解析 ``UserRef.encode()`` 生成的规范字符串。

        只接受规范编码：每个字段必须与解码后重新编码的结果完全一致。

        Raises:
            TypeError: value 不是字符串。
            ValueError: 种类不是 ``user``、字段数不符、编码无效，或字段未通过校验。
        """
        if not isinstance(value, str):
            raise TypeError("encoded UserRef must be a string")

        kind, *components = value.split(":")
        if kind != "user":
            raise ValueError(f"invalid kind for 'user' Ref: {kind!r}")
        if len(components) != 2:
            raise ValueError("invalid field count for 'user' Ref")
        namespace, user_id = components
        return cls(
            namespace=_decode_component(namespace),
            id=_decode_component(user_id),
        )


@dataclass(frozen=True, slots=True)
class SceneRef:
    """场景实体引用。

    Attributes:
        namespace: 场景 ID 所属的身份命名空间。
        type: UniRef 定义的场景种类。
        id: 场景在该命名空间内的单个规范 ID。
    """

    namespace: str
    type: SceneKind
    id: str

    def __post_init__(self) -> None:
        _validate_component("namespace", self.namespace)
        if not isinstance(self.type, SceneKind):
            raise TypeError("type must be a SceneKind")
        _validate_component("id", self.id)

    def encode(self) -> str:
        """把场景引用编码为可持久化的规范字符串。

        格式为 ``scene:<namespace>:<type>:<id>``，各字段按 strict UTF-8 百分号编码。
        """
        return (
            f"scene:{_encode_component(self.namespace)}:"
            f"{_encode_component(self.type.value)}:{_encode_component(self.id)}"
        )

    @classmethod
    def decode(cls, value: str) -> Self:
        """解析 ``SceneRef.encode()`` 生成的规范字符串。

        只接受规范编码：每个字段必须与解码后重新编码的结果完全一致。

        Raises:
            TypeError: value 不是字符串。
            ValueError: 种类不是 ``scene``、字段数不符、场景种类或编码无效，
                或字段未通过校验。
        """
        if not isinstance(value, str):
            raise TypeError("encoded SceneRef must be a string")

        kind, *components = value.split(":")
        if kind != "scene":
            raise ValueError(f"invalid kind for 'scene' Ref: {kind!r}")
        if len(components) != 3:
            raise ValueError("invalid field count for 'scene' Ref")
        namespace, scene_type, scene_id = components
        decoded_scene_type = _decode_component(scene_type)
        try:
            scene_kind = SceneKind(decoded_scene_type)
        except ValueError as error:
            raise ValueError(f"unknown scene kind: {decoded_scene_type!r}") from error
        return cls(
            namespace=_decode_component(namespace),
            type=scene_kind,
            id=_decode_component(scene_id),
        )
