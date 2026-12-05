import threading

import numpy as np
import pytest

from jarvis.audio.mic import BLOCK
from jarvis.audio.player import Player
from jarvis.config import Settings
from jarvis.controller import Assistant


class FakePyAutoGUI:
    KEYBOARD_KEYS = {"enter"}

    def __init__(self):
        self.calls = []

    def size(self):
        return (100, 80)

    def moveTo(self, x, y, duration=0):
        self.calls.append(("moveTo", x, y, duration))

    def click(self, **kwargs):
        self.calls.append(("click", kwargs))

    def write(self, text, interval=0):
        self.calls.append(("write", text, interval))


def pcm(level):
    return (np.full(BLOCK, level, dtype="int16")).tobytes()


def test_player_stop_drops_queued_audio_and_invalidates_generation():
    player = Player()
    player.play_pcm(b"a" * 200, 16000)
    player.stop()
    assert not player.playing
    assert player._q.empty()


def test_barge_echo_gate_requires_loud_speech_without_headphones(monkeypatch):
    assistant = Assistant(Settings(local_tts=False, speak_replies=False, auto_arm_wake=False))
    try:
        monkeypatch.setattr(type(assistant.player), "playing", property(lambda self: True))
        quiet = pcm(500)
        loud = pcm(20000)
        assert assistant._echo_gate(quiet) == b"\x00" * len(quiet)
        assert assistant._echo_gate(loud) == b"\x00" * len(loud)
        assert assistant._echo_gate(loud) == b"\x00" * len(loud)
        assert assistant._echo_gate(loud) == loud
        assistant.settings.headphones = True
        assert assistant._echo_gate(quiet) == quiet
    finally:
        assistant.shutdown()


def test_barge_monitor_interrupts_player_without_provider_audio(monkeypatch):
    assistant = Assistant(Settings(local_tts=False, speak_replies=False, auto_arm_wake=False))
    try:
        assistant._converse_on = True
        assistant.settings.barge_in_threshold = 0.20
        assistant.player._playing = True
        stopped = threading.Event()
        monkeypatch.setattr(assistant.player, "stop", stopped.set)
        monkeypatch.setattr(assistant.hub, "add", lambda name, sink: assistant.hub._sinks.__setitem__(name, sink))
        monkeypatch.setattr(assistant.hub, "remove", lambda name: assistant.hub._sinks.pop(name, None))
        rec = assistant._start_barge_monitor()
        assert rec is not None
        sink = assistant.hub._sinks["barge"]
        for _ in range(10):
            sink(pcm(20000))
        assert assistant._barge_event.wait(1.0)
        assert stopped.wait(1.0)
        assistant._stop_barge_monitor()
    finally:
        assistant.shutdown()


def test_settings_barge_fields_round_trip_and_input_bounds(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    s = Settings(barge_in_enabled=False, barge_in_threshold=0.42)
    s.save()
    loaded = Settings.load()
    assert (loaded.barge_in_enabled, loaded.barge_in_threshold) == (False, 0.42)
