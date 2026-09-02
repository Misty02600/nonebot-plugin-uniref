import pytest

from nonebot_plugin_uniref import (
    SceneKind,
    SceneRef,
    UserRef,
    decode_ref,
    encode_ref,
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
    assert encode_ref(ref) == encoded
    assert decode_ref(encoded) == ref


def test_ref_codec_preserves_unicode_normalization_forms() -> None:
    nfc = UserRef(namespace="QQClient", id="\u00e9")
    nfd = UserRef(namespace="QQClient", id="e\u0301")

    assert nfc != nfd
    assert encode_ref(nfc) != encode_ref(nfd)


def test_codec_does_not_apply_platform_id_rules() -> None:
    ref = UserRef(namespace="QQClient", id="not-a-qq-number")

    assert decode_ref(encode_ref(ref)) == ref


@pytest.mark.parametrize(
    "value",
    [
        "other:QQClient:123",
        "uniref:v1:user:QQClient:123",
        "v1:user:QQClient:123",
        "member:QQClient:123",
        "user:QQClient",
        "scene:Discord:channel_text",
        "scene:Discord:unknown:456",
        "user:QQClient:%31%32%33",
        "user:QQClient:%ff",
        "user::123",
    ],
)
def test_decode_ref_rejects_invalid_or_noncanonical_values(value: str) -> None:
    with pytest.raises(
        ValueError,
        match=r"invalid|unsupported|unknown|canonical|must not be empty",
    ):
        decode_ref(value)


def test_codec_rejects_unsupported_types() -> None:
    with pytest.raises(TypeError):
        encode_ref(object())  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        decode_ref(b"user:QQClient:123")  # type: ignore[arg-type]


def test_decode_ref_normalizes_raw_invalid_unicode_error() -> None:
    with pytest.raises(ValueError, match="invalid UTF-8"):
        decode_ref("user:QQClient:\ud800")


def test_decode_ref_restores_scene_kind() -> None:
    ref = decode_ref("scene:Discord:channel_text:456")

    assert isinstance(ref, SceneRef)
    assert ref.type is SceneKind.CHANNEL_TEXT
