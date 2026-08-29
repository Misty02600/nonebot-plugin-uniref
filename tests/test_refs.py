from dataclasses import fields

import pytest

from nonebot_plugin_uniref import SceneRef, UserRef


def test_ref_public_fields_use_namespace() -> None:
    assert tuple(field.name for field in fields(UserRef)) == ("namespace", "id")
    assert tuple(field.name for field in fields(SceneRef)) == (
        "namespace",
        "type",
        "id",
    )
    assert not hasattr(UserRef(namespace="QQClient", id="123"), "scope")
    assert not hasattr(
        SceneRef(namespace="QQClient", type="group", id="456"),
        "scope",
    )


def test_refs_are_immutable_hashable_values() -> None:
    user = UserRef(namespace="QQClient", id="123")

    assert user == UserRef(namespace="QQClient", id="123")
    assert len({user, UserRef(namespace="QQClient", id="123")}) == 1
    with pytest.raises(AttributeError):
        user.id = "456"  # type: ignore[misc]


@pytest.mark.parametrize(
    ("ref_type", "kwargs"),
    [
        (UserRef, {"namespace": "", "id": "123"}),
        (UserRef, {"namespace": "QQClient", "id": ""}),
        (SceneRef, {"namespace": "QQClient", "type": "", "id": "456"}),
    ],
)
def test_refs_reject_empty_components(ref_type: type, kwargs: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        ref_type(**kwargs)


def test_refs_reject_lone_surrogates() -> None:
    with pytest.raises(ValueError, match="valid UTF-8"):
        UserRef(namespace="QQClient", id="\ud800")
