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
                namespace="QQAPI:应用:一/%:c2c",
                id="user/openid:一",
            ),
            "user:QQAPI%3A%E5%BA%94%E7%94%A8%3A%E4%B8%80%2F%25%3Ac2c:"
            "user%2Fopenid%3A%E4%B8%80",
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
                namespace="Telegram",
                type=SceneKind.CHANNEL_TEXT,
                id="-1001234567890:7",
            ),
            "scene:Telegram:channel_text:-1001234567890%3A7",
        ),
        (
            SceneRef(
                namespace="Telegram",
                type=SceneKind.CHANNEL_TEXT,
                id="123:7",
            ),
            "scene:Telegram:channel_text:123%3A7",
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
