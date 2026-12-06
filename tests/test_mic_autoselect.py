"""Automatic microphone choice skips virtual and silent inputs; a plain "Jarvis" can wake."""
import sys
from types import SimpleNamespace

from jarvis.audio import mic
from jarvis.audio.wake import matches_wake

DEVICES = [
    {"name": "Microsoft Sound Mapper - Input", "max_input_channels": 2, "hostapi": 0},
    {"name": "Microphone (Voicemod)", "max_input_channels": 2, "hostapi": 0},
    {"name": "Microphone (2- SteelSeries Alia", "max_input_channels": 1, "hostapi": 0},
    {"name": "Headset Microphone (2- SteelSer", "max_input_channels": 1, "hostapi": 0},
    {"name": "Speakers", "max_input_channels": 0, "hostapi": 0},
    {"name": "Microphone (WASAPI copy)", "max_input_channels": 1, "hostapi": 1},
]


def _fake(monkeypatch, default):
    fake = SimpleNamespace(query_devices=lambda: DEVICES, default=SimpleNamespace(device=(default, 4)))
    monkeypatch.setitem(sys.modules, "sounddevice", fake)


def test_saved_device_is_kept(monkeypatch):
    _fake(monkeypatch, 1)
    assert mic.resolve_input_device(3) == 3


def test_real_default_is_used(monkeypatch):
    _fake(monkeypatch, 2)
    assert mic.resolve_input_device(-1) is None


def test_virtual_default_is_skipped_for_a_real_mic_on_the_same_host(monkeypatch):
    _fake(monkeypatch, 1)
    assert mic.resolve_input_device(-1) in {2, 3}


def test_silent_inputs_are_excluded(monkeypatch):
    _fake(monkeypatch, 2)
    assert mic.resolve_input_device(-1, {2}) == 3
    assert mic.resolve_input_device(-1, {2, 3}) == -2


def test_hub_moves_off_an_all_zero_input(monkeypatch):
    from jarvis.audio import hub as hub_mod
    opened = []

    class Stream:
        active = True
        def start(self): pass
        def abort(self): pass
        def close(self): pass

    fake = SimpleNamespace(query_devices=lambda: DEVICES, default=SimpleNamespace(device=(1, 4)),
                           RawInputStream=lambda **kw: opened.append(kw.get("device")) or Stream())
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    hub = hub_mod.MicHub()
    hub.add("test", lambda _c: None)
    first = opened[-1]
    assert first in {2, 3}
    hub._skip_silent_input()          # what the silence watchdog runs after ~2.5 s of zeros
    assert opened[-1] in {2, 3} and opened[-1] != first
    hub.stop_all()


def test_watchdog_counts_only_exact_zeros():
    from jarvis.audio.hub import MicHub
    hub = MicHub.__new__(MicHub)
    hub._device, hub._switching, hub._zero_run = -1, False, 0
    hub._watch_silence(b"\x01\x00" * 640)
    assert hub._zero_run == 0
    hub._watch_silence(b"\x00" * 1280)
    assert hub._zero_run == 1


def test_plain_name_wakes_only_when_enabled():
    assert not matches_wake("jarvis")
    assert matches_wake("jarvis", name_only=True)
    assert matches_wake("jarvis what time is it", name_only=True)
    assert not matches_wake("hi john", name_only=True)
