from dataclasses import fields

import pytest

from nonebot_plugin_uniref import SceneKind, SceneRef, UserRef


def test_ref_public_fields_use_namespace() -> None:
    assert tuple(field.name for field in fields(UserRef)) == ("namespace", "id")
    assert tuple(field.name for field in fields(SceneRef)) == (
        "namespace",
        "type",
        "id",
    )
    assert not hasattr(UserRef(namespace="QQClient", id="123"), "scope")
    assert not hasattr(
        SceneRef(namespace="QQClient", type=SceneKind.GROUP, id="456"),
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
        (
            SceneRef,
            {"namespace": "", "type": SceneKind.GROUP, "id": "456"},
        ),
        (
            SceneRef,
            {"namespace": "QQClient", "type": SceneKind.GROUP, "id": ""},
        ),
    ],
)
def test_refs_reject_empty_components(
    ref_type: type,
    kwargs: dict[str, str | SceneKind],
) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        ref_type(**kwargs)


def test_refs_reject_lone_surrogates() -> None:
    with pytest.raises(ValueError, match="valid UTF-8"):
        UserRef(namespace="QQClient", id="\ud800")


@pytest.mark.parametrize(
    ("ref_type", "kwargs"),
    [
        (UserRef, {"namespace": 1, "id": "123"}),
        (UserRef, {"namespace": "QQClient", "id": 123}),
    ],
)
def test_refs_reject_non_string_components(
    ref_type: type,
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(TypeError, match="must be a string"):
        ref_type(**kwargs)


@pytest.mark.parametrize("scene_type", ["group", "", 1])
def test_scene_ref_requires_scene_kind(scene_type: object) -> None:
    with pytest.raises(TypeError, match="must be a SceneKind"):
        SceneRef(namespace="QQClient", type=scene_type, id="456")  # type: ignore[arg-type]
