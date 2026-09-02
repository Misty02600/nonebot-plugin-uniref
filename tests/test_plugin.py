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


def test_ref_target_conversion_uses_distinct_public_name() -> None:
    assert callable(uniref.ref_to_target)
    assert not hasattr(uniref, "to_target")


def test_ref_context_is_the_only_event_ref_dependency() -> None:
    assert uniref.RefContext
    assert callable(uniref.get_parent_scene_ref)
    assert not hasattr(uniref, "EventUserRef")
    assert not hasattr(uniref, "EventSceneRef")
