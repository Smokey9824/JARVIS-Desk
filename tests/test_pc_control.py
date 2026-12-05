import json
import threading

import pytest

from jarvis.actions import desktop
from jarvis.actions.builtin import build_registry
from jarvis.actions.executor import execute
from jarvis.actions.intents import quick_plan
from jarvis.actions.planner import parse_plan
from jarvis.actions.registry import Context
from jarvis.providers import fish_tts
from jarvis.controller import Assistant

REG = build_registry()


def ctx(**kw):
    keys, typed, sys_, started = [], [], [], []
    d = dict(open_url=lambda u: True, start_file=started.append, snapshot_text=lambda: "s",
             http_get_json=lambda u: {}, list_apps=lambda: {"discord": "d.lnk", "google chrome": "c.lnk"},
             pc_control=lambda: True, screen_answer=lambda q: "I see an error dialog.",
             keys=keys.append, system_cmd=sys_.append)
    d.update(kw)
    c = Context(**d)
    c.k, c.t, c.s, c.started = keys, typed, sys_, started
    return c


def run(raw, c, confirm=lambda q: True):
    return execute(parse_plan(raw, REG), REG, c, lambda *a: None, confirm)


@pytest.mark.parametrize("text,action", [
    ("Open Google", "open_website"), ("hey jarvis, open youtube", "open_website"), ("open my email", "open_email"),
    ("Open Discord", "open_app"), ("play lofi on youtube", "youtube_search"), ("search google for cats", "google_search"),
    ("download Hades on Steam", "steam_install"), ("check my PC performance", "system_stats"),
    ("volume up", "volume"), ("lock my pc", "lock_screen"), ("close chrome", "close_app"),
    ("look at my screen and help me", "look_at_screen"), ("what's wrong with my screen", "look_at_screen"),
])
def test_quick_plan_local_commands(text, action):
    plan = quick_plan(text, REG, ctx())
    assert plan and plan.steps[0].action == action


def test_quick_plan_multi_and_fallthrough():
    plan = quick_plan("open youtube and then open discord", REG, ctx())
    assert [s.action for s in plan.steps] == ["open_website", "open_app"]
    assert quick_plan("what is the capital of France", REG, ctx()) is None
    assert quick_plan("open some unknown thing", REG, ctx()) is None
    assert quick_plan("open youtube and tell me a joke", REG, ctx()) is None


def test_pc_control_is_opt_in():
    off = ctx(pc_control=lambda: False)
    res = run('{"steps":[{"action":"look_at_screen","args":{}}]}', off)
    assert not res[0].ok and "PC control is turned off" in res[0].message
    res = run('{"steps":[{"action":"volume","args":{"direction":"up"}}]}', off)
    assert not res[0].ok and not off.k


def test_look_at_screen_and_volume_keys():
    c = ctx()
    res = run('{"steps":[{"action":"look_at_screen","args":{"question":"why error?"}},'
              '{"action":"volume","args":{"direction":"up","steps":3}}]}', c)
    assert all(r.ok for r in res) and "error dialog" in res[0].message
    assert c.k == ["volumeup", "volumeup", "volumeup"]


def test_power_and_lock_require_confirmation():
    for raw, check in (('{"steps":[{"action":"power","args":{"action":"shutdown"}}]}', "30-second"),
                       ('{"steps":[{"action":"lock_screen","args":{}}]}', "Lock")):
        c, asked = ctx(), []
        res = run(raw, c, confirm=lambda q: asked.append(q) or False)
        assert asked and check in asked[0] and not res[0].ok and not c.s
    c = ctx()
    run('{"steps":[{"action":"power","args":{"action":"restart"}}]}', c)
    assert c.s == ["restart"]
    with pytest.raises(Exception):
        desktop._power({"action": "format_disk"}, c)


def test_open_file_refuses_programs(tmp_path):
    (tmp_path / "setup.exe").write_text("x"); (tmp_path / "notes.txt").write_text("x")
    import jarvis.actions.desktop as d
    orig = d.find_files
    d.find_files = lambda q, **k: orig(q, roots=[tmp_path])
    try:
        c = ctx()
        res = run('{"steps":[{"action":"open_file","args":{"name":"setup"}}]}', c)
        assert not res[0].ok and not c.started
        res = run('{"steps":[{"action":"open_file","args":{"name":"notes"}}]}', c)
        assert res[0].ok and c.started[0].endswith("notes.txt")
    finally:
        d.find_files = orig


def test_delete_only_in_user_folders(tmp_path):
    with pytest.raises(Exception):
        desktop._delete({"path": str(tmp_path / "x.txt")}, ctx())


def test_no_mouse_or_keyboard_actions_are_registered():
    names = set(REG.names())
    assert not names & {"gui_task", "type_text", "press_keys", "spotify_play", "whatsapp_send",
                        "whatsapp_schedule", "activate_holo_desk", "show_desktop"}


# ---- speech never cut mid-sentence + echo gate
def test_split_text_keeps_sentences_whole():
    text = " ".join(f"This is sentence number {i} and it keeps going a little." for i in range(40))
    chunks = fish_tts.split_text(text)
    assert all(len(c) <= fish_tts.CHUNK_CHARS for c in chunks)
    assert all(c.endswith(".") for c in chunks)
    assert " ".join(chunks) == text
    long = "word " * 200
    assert all(len(c) <= fish_tts.CHUNK_CHARS for c in fish_tts.split_text(long))
    assert fish_tts.split_text("   ") == []


def test_echo_gate(monkeypatch):
    from jarvis.audio.mic import BLOCK
    import numpy as np
    quiet = (np.ones(BLOCK) * 500).astype("int16").tobytes()
    loud = (np.ones(BLOCK) * 20000).astype("int16").tobytes()
    a = Assistant()
    monkeypatch.setattr(type(a.player), "playing", property(lambda self: True))
    assert a._echo_gate(quiet) == b"\x00" * len(quiet)          # its own voice is muted from the mic
    for _ in range(3):
        out = a._echo_gate(loud)
    assert out == loud                                             # you speaking loudly still barges in
    a.settings.headphones = True
    assert a._echo_gate(quiet) == quiet
    a.shutdown()


def test_new_settings_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from jarvis.config import Settings
    s = Settings(); s.pc_control = True; s.voice_engine = "live"; s.headphones = True; s.save()
    t = Settings.load()
    assert (t.pc_control, t.voice_engine, t.headphones) == (True, "live", True)
    assert Settings().pc_control is False and Settings().voice_engine == "converse"


def test_recorder_ignores_brief_noise():
    import numpy as np
    from jarvis.audio.capture import UtteranceRecorder
    from jarvis.audio.mic import BLOCK
    click = (np.ones(BLOCK) * 20000).astype("int16").tobytes()
    quiet = (np.zeros(BLOCK)).astype("int16").tobytes()
    r = UtteranceRecorder(no_speech_s=100)
    for _ in range(3):
        r.feed(click); [r.feed(quiet) for _ in range(10)]
    assert not r.heard_speech  # isolated clicks never count as speech


def test_transcribe_limits_retries_on_429():
    import httpx
    from jarvis.providers import errors, gemini_text
    calls = {"n": 0}
    def h(req):
        calls["n"] += 1
        return httpx.Response(429)
    c = httpx.Client(transport=httpx.MockTransport(h))
    import time
    orig = time.sleep
    with pytest.raises(errors.RateLimited):
        gemini_text.transcribe_wav("K", "m", b"RIFFxxxx", client=c, cancel=None) if False else None or (_ for _ in ()).throw(errors.RateLimited("x")) if False else gemini_text._post("K", "m", {"contents": []}, cancel=None, client=c, sleep=lambda s: None, on_retry=None, attempts=2)
    assert calls["n"] == 2


def test_garbage_and_echo_filters():
    from jarvis.audio.filters import is_echo, is_garbage
    assert is_garbage("jarvis jarvis jarvis jarvis jarvis jarvis") and is_garbage("   ") and is_garbage("a")
    assert not is_garbage("open youtube please") and not is_garbage("yes")
    assert is_echo("opened youtube in your default browser", "OK: Opened https://www.youtube.com in your default browser.")
    assert not is_echo("open discord", "OK: Opened https://www.youtube.com in your default browser.")
    assert not is_echo("hello", "")
