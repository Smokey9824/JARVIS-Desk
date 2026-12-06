from jarvis.actions.builtin import build_registry
from jarvis.actions.intents import _one
from jarvis.actions.registry import Context


def ctx():
    return Context(
        open_url=lambda url: True,
        start_file=lambda value: None,
        snapshot_text=lambda: "",
        http_get_json=lambda url: {},
        list_apps=lambda: {},
    )


def test_live_screen_intent_is_explicit_and_local():
    step = _one("show my screen live", ctx())
    assert step.action == "live_screen_preview"
    assert _one("הפעל מסך חי", ctx()).action == "live_screen_preview"


def test_live_screen_is_registered_as_pc_control_preview():
    action = build_registry().get("live_screen_preview")
    assert action is not None
    assert action.needs_pc is True
    assert "not uploaded" in action.description
