from nonebot_plugin_uniref import __plugin_meta__


def test_plugin_metadata() -> None:
    assert __plugin_meta__.name == "UniRef"
    assert __plugin_meta__.type == "library"
    assert __plugin_meta__.supported_adapters == {
        "~onebot.v11",
        "~milky",
        "~telegram",
        "~discord",
        "~qq",
        "~feishu",
    }
