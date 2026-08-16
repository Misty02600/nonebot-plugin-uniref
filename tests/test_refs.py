import pytest

from nonebot_plugin_uniref import SceneRef, UserRef


def test_refs_are_immutable_hashable_values() -> None:
    user = UserRef(scope="QQClient", id="123")

    assert user == UserRef(scope="QQClient", id="123")
    assert len({user, UserRef(scope="QQClient", id="123")}) == 1
    with pytest.raises(AttributeError):
        user.id = "456"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("ref_type", "kwargs"),
    [
        (UserRef, {"scope": "", "id": "123"}),
        (UserRef, {"scope": "QQClient", "id": ""}),
        (SceneRef, {"scope": "QQClient", "type": "", "id": "456"}),
    ],
)
def test_refs_reject_empty_components(ref_type: type, kwargs: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        ref_type(**kwargs)
