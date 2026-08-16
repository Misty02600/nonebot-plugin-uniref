import pytest

from nonebot_plugin_uniref import SceneRef, UserRef, decode_ref, encode_ref


@pytest.mark.parametrize(
    "ref",
    [
        UserRef(scope="satori:公司-a", id="用户/一:123"),
        SceneRef(scope="Discord", type="channel_text", id="987"),
    ],
)
def test_ref_codec_round_trip(ref: UserRef | SceneRef) -> None:
    assert decode_ref(encode_ref(ref)) == ref


def test_ref_codec_has_one_canonical_output() -> None:
    ref = UserRef(scope="satori:公司-a", id="123:456")

    assert encode_ref(ref) == ("uniref:v1:user:satori%3A%E5%85%AC%E5%8F%B8-a:123%3A456")


@pytest.mark.parametrize(
    "value",
    [
        "other:v1:user:QQClient:123",
        "uniref:v2:user:QQClient:123",
        "uniref:v1:member:QQClient:123",
        "uniref:v1:user:QQClient",
        "uniref:v1:user:QQClient:%31%32%33",
        "uniref:v1:user:QQClient:%ff",
        "uniref:v1:user::123",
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
        decode_ref(b"uniref:v1:user:QQClient:123")  # type: ignore[arg-type]
