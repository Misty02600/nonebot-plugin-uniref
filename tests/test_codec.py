import pytest

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    UserRef,
)


@pytest.mark.parametrize(
    ("ref", "encoded"),
    [
        (
            UserRef(
                namespace="命名空间:一/%",
                id="user/openid:一",
            ),
            "user:%E5%91%BD%E5%90%8D%E7%A9%BA%E9%97%B4%3A%E4%B8%80%2F%25:"
            "user%2Fopenid%3A%E4%B8%80",
        ),
        (
            UserRef(
                namespace="QQAPI:app-1:group:group-openid",
                id="member-openid",
            ),
            "user:QQAPI%3Aapp-1%3Agroup%3Agroup-openid:member-openid",
        ),
        (
            UserRef(
                namespace="QQAPI:app-1:guild:guild-1",
                id="guild-user-1",
            ),
            "user:QQAPI%3Aapp-1%3Aguild%3Aguild-1:guild-user-1",
        ),
        (
            SceneRef(
                namespace="Discord",
                type=SceneKind.CHANNEL_TEXT,
                id="456",
            ),
            "scene:Discord:channel_text:456",
        ),
        (
            SceneRef(
                namespace="Telegram:-1001234567890",
                type=SceneKind.CHANNEL_TEXT,
                id="7",
            ),
            "scene:Telegram%3A-1001234567890:channel_text:7",
        ),
        (
            SceneRef(
                namespace="Telegram:123",
                type=SceneKind.CHANNEL_TEXT,
                id="7",
            ),
            "scene:Telegram%3A123:channel_text:7",
        ),
    ],
)
def test_ref_codec_has_one_canonical_round_trip(
    ref: UserRef | SceneRef,
    encoded: str,
) -> None:
    assert ref.encode() == encoded
    assert type(ref).decode(encoded) == ref


def test_ref_codec_preserves_unicode_normalization_forms() -> None:
    nfc = UserRef(namespace="QQClient", id="\u00e9")
    nfd = UserRef(namespace="QQClient", id="e\u0301")

    assert nfc != nfd
    assert nfc.encode() != nfd.encode()


def test_codec_does_not_apply_platform_id_rules() -> None:
    ref = UserRef(namespace="QQClient", id="not-a-qq-number")

    assert UserRef.decode(ref.encode()) == ref


@pytest.mark.parametrize(
    "value",
    [
        "",
        "other:QQClient:123",
        "uniref:v1:user:QQClient:123",
        "v1:user:QQClient:123",
        "member:QQClient:123",
        "user:QQClient",
        "user:QQClient:123:extra",
        "user:QQClient:%31%32%33",
        "user:QQClient:%ff",
        "user::123",
    ],
)
def test_user_ref_decode_rejects_invalid_or_noncanonical_values(value: str) -> None:
    with pytest.raises(
        ValueError,
        match=r"invalid|unsupported|unknown|canonical|must not be empty",
    ):
        UserRef.decode(value)


@pytest.mark.parametrize(
    "value",
    [
        "",
        "other:Discord:channel_text:456",
        "uniref:v1:scene:Discord:channel_text:456",
        "v1:scene:Discord:channel_text:456",
        "scene:Discord:channel_text",
        "scene:Discord:channel_text:456:extra",
        "scene:Discord:unknown:456",
        "scene:Discord:%67roup:456",
        "scene:Discord:group:%34%35%36",
        "scene:Discord:group:%ff",
        "scene::group:456",
        "scene:Discord:group:",
    ],
)
def test_scene_ref_decode_rejects_invalid_or_noncanonical_values(value: str) -> None:
    with pytest.raises(
        ValueError,
        match=r"invalid|unsupported|unknown|canonical|must not be empty",
    ):
        SceneRef.decode(value)


def test_decode_rejects_cross_kind_refs() -> None:
    with pytest.raises(ValueError, match="invalid kind"):
        UserRef.decode("scene:Discord:channel_text:456")
    with pytest.raises(ValueError, match="invalid kind"):
        SceneRef.decode("user:QQClient:123")


def test_decode_rejects_non_string_values() -> None:
    with pytest.raises(TypeError, match="must be a string"):
        UserRef.decode(b"user:QQClient:123")  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be a string"):
        SceneRef.decode(b"scene:Discord:channel_text:456")  # type: ignore[arg-type]


def test_decode_normalizes_raw_invalid_unicode_error() -> None:
    with pytest.raises(ValueError, match="invalid UTF-8"):
        UserRef.decode("user:QQClient:\ud800")
    with pytest.raises(ValueError, match="invalid UTF-8"):
        SceneRef.decode("scene:Discord:channel_text:\ud800")


def test_scene_ref_decode_restores_scene_kind() -> None:
    ref = SceneRef.decode("scene:Discord:channel_text:456")

    assert isinstance(ref, SceneRef)
    assert ref.type is SceneKind.CHANNEL_TEXT
