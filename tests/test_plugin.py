import nonebot_plugin_uniref as uniref


def test_plugin_metadata() -> None:
    assert uniref.__plugin_meta__.name == "UniRef"
    assert uniref.__plugin_meta__.type == "library"
    assert uniref.__plugin_meta__.supported_adapters == {
        "~onebot.v11",
        "~milky",
        "~telegram",
        "~discord",
        "~qq",
        "~feishu",
    }
