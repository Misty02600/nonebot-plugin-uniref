import pytest

from nonebot_plugin_uniref import SceneRef, UserRef, decode_ref, encode_ref


@pytest.mark.parametrize(
    ("ref", "encoded"),
    [
        (
            UserRef(
                namespace="QQAPI:c2c:应用:一/%",
                id="user/openid:一",
            ),
            "user:QQAPI%3Ac2c%3A%E5%BA%94%E7%94%A8%3A%E4%B8%80%2F%25:"
            "user%2Fopenid%3A%E4%B8%80",
        ),
        (
            SceneRef(namespace="Discord", type="channel_text", id="456"),
            "scene:Discord:channel_text:456",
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


@pytest.mark.parametrize(
    "value",
    [
        "other:QQClient:123",
        "uniref:v1:user:QQClient:123",
        "v1:user:QQClient:123",
        "member:QQClient:123",
        "user:QQClient",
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
