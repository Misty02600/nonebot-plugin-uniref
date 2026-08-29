from dataclasses import dataclass


def _validate_component(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value:
        raise ValueError(f"{name} must not be empty")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeEncodeError as error:
        raise ValueError(f"{name} must be valid UTF-8 text") from error


@dataclass(frozen=True, slots=True)
class UserRef:
    """用户实体引用。

    Attributes:
        namespace: 用户 ID 所属的身份命名空间。
        id: 用户在该范围内的 ID。
    """

    namespace: str
    id: str

    def __post_init__(self) -> None:
        _validate_component("namespace", self.namespace)
        _validate_component("id", self.id)


@dataclass(frozen=True, slots=True)
class SceneRef:
    """场景实体引用。

    Attributes:
        namespace: 场景 ID 所属的身份命名空间。
        type: 场景类型。
        id: 场景在该范围内的完整规范标识，未必等于 Uninfo 的原始场景 ID。
    """

    namespace: str
    type: str
    id: str

    def __post_init__(self) -> None:
        _validate_component("namespace", self.namespace)
        _validate_component("type", self.type)
        _validate_component("id", self.id)
