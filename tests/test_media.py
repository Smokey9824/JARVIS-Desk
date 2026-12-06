import threading

import pytest

from jarvis.actions import builtin, intents
from jarvis.actions.desktop import _media_search, _set_sleep_timer
from jarvis.actions.registry import ActionError, Context
from jarvis.system.media import TimerService


def ctx(opened, keys=None, apps=None, timer=None):
    return Context(open_url=lambda url: opened.append(url) or True, start_file=lambda _: None,
                   snapshot_text=lambda: "", http_get_json=lambda _: {}, list_apps=lambda: apps or {},
                   pc_control=lambda: True, keys=(keys or []).append,
                   set_sleep_timer=timer)


def test_media_search_urls():
    opened = []
    _media_search({"query": "Daily Mix & jazz", "source": "youtube"}, ctx(opened))
    assert opened[-1] == "https://www.youtube.com/results?search_query=Daily+Mix+%26+jazz"
    with pytest.raises(ActionError):
        _media_search({"query": "playlist", "source": "spotify"}, ctx(opened))
    _media_search({"query": "flac", "source": "local"}, ctx(opened))
    assert opened[-1].startswith("search-ms:query=flac&crumb=location:")


@pytest.mark.parametrize("minutes", [0, 241, True, 1.5, "10"])
def test_sleep_timer_is_strictly_bounded(minutes):
    with pytest.raises(ActionError):
        _set_sleep_timer({"minutes": minutes}, ctx([], timer=lambda _: None))


def test_sleep_timer_callback_is_controller_owned():
    calls = []
    _set_sleep_timer({"minutes": 10}, ctx([], timer=calls.append))
    assert calls == [10]


@pytest.mark.parametrize(("text", "action", "args"), [
    ("next track", "media_next", {}),
    ("pause the music", "media_play_pause", {}),
    ("העבר לשיר הבא", "media_next", {}),
    ("השהה את המוזיקה", "media_play_pause", {}),
    ("הגדר טיימר שינה ל-15 דקות", "set_sleep_timer", {"minutes": 15}),
])
def test_media_intents(text, action, args):
    plan = intents.quick_plan(text, builtin.build_registry(), ctx([]))
    if action is None:
        assert plan is None
    else:
        assert plan and plan.steps[0].action == action and plan.steps[0].args == args


def test_timer_service_replaces_and_cancels(monkeypatch):
    service = TimerService()
    started = []
    class FakeTimer:
        def __init__(self, *_args, **_kwargs): self.cancelled = False
        def start(self): started.append(self)
        def cancel(self): self.cancelled = True
        def is_alive(self): return not self.cancelled
    monkeypatch.setattr(threading, "Timer", FakeTimer)
    service.schedule(1, lambda: None)
    first = started[-1]
    service.schedule(2, lambda: None)
    assert first.cancelled and len(started) == 2
    service.cancel()
    assert started[-1].cancelled
