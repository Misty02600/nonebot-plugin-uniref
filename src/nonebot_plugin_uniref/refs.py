from dataclasses import dataclass


def _validate_component(name: str, value: str) -> None:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    if not value:
        raise ValueError(f"{name} must not be empty")


@dataclass(frozen=True, slots=True)
class UserRef:
    """用户实体引用。

    Attributes:
        scope: 用户 ID 所属的平台或实例范围。
        id: 用户在该范围内的 ID。
    """

    scope: str
    id: str

    def __post_init__(self) -> None:
        _validate_component("scope", self.scope)
        _validate_component("id", self.id)


@dataclass(frozen=True, slots=True)
class SceneRef:
    """场景实体引用。

    Attributes:
        scope: 场景 ID 所属的平台或实例范围。
        type: 场景类型。
        id: 场景在该范围内的完整规范标识，未必等于 Uninfo 的原始场景 ID。
    """

    scope: str
    type: str
    id: str

    def __post_init__(self) -> None:
        _validate_component("scope", self.scope)
        _validate_component("type", self.type)
        _validate_component("id", self.id)
