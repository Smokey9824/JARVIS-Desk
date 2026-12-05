from __future__ import annotations
import json
import sys
from types import SimpleNamespace

from jarvis import config
from jarvis.system import devices


def test_input_enumeration_filters_non_inputs(monkeypatch):
    fake = SimpleNamespace(
        query_devices=lambda: [{"name": "Speakers", "max_input_channels": 0},
                               {"name": "Desk mic", "max_input_channels": 2}],
        default=SimpleNamespace(device=(1, 3)),
    )
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    found, default = devices.enumerate_input_devices()
    assert [(d.index, d.name) for d in found] == [(1, "Desk mic")]
    assert default == 1


def test_camera_probe_is_explicit_and_releases_all(monkeypatch):
    opened = []

    class Capture:
        def __init__(self, index):
            opened.append(index)
        def isOpened(self):
            return self.index in (0, 2) if hasattr(self, "index") else False
        def release(self):
            pass

    # Keep the fake deliberately simple: indices 0 and 2 report available.
    class Capture:
        def __init__(self, index):
            self.index = index
            opened.append(index)
        def isOpened(self):
            return self.index in (0, 2)
        def release(self):
            pass

    monkeypatch.setitem(sys.modules, "cv2", SimpleNamespace(VideoCapture=Capture))
    assert [d.index for d in devices.probe_camera_devices()] == [0, 2]
    assert opened == list(range(6))


def test_settings_device_and_threshold_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    original = config.Settings(mic_device=3, camera_device=2, mic_threshold=0.137)
    original.save()
    loaded = config.Settings.load()
    assert loaded.mic_device == 3
    assert loaded.camera_device == 2
    assert loaded.mic_threshold == 0.137
    data = json.loads((tmp_path / "JARVIS" / "settings.json").read_text())
    assert data["mic_device"] == 3 and data["camera_device"] == 2


def test_mic_stream_passes_selected_device(monkeypatch):
    from jarvis.audio import mic
    calls = []

    class Stream:
        active = True
        def start(self):
            pass
        def abort(self):
            pass
        def close(self):
            pass

    fake = SimpleNamespace(
        query_devices=lambda: [{"max_input_channels": 1}],
        RawInputStream=lambda **kwargs: calls.append(kwargs) or Stream(),
    )
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    stream = mic.MicStream(lambda _chunk: None, device=4)
    stream.start()
    assert calls[0]["device"] == 4
    stream.stop()


def test_mic_stream_falls_back_to_system_default(monkeypatch):
    from jarvis.audio import mic
    calls = []

    class Stream:
        active = True
        def start(self):
            pass
        def abort(self):
            pass
        def close(self):
            pass

    def open_stream(**kwargs):
        calls.append(kwargs)
        if kwargs.get("device") == 9:
            raise RuntimeError("device unavailable")
        return Stream()

    fake = SimpleNamespace(query_devices=lambda: [{"max_input_channels": 1}],
                           RawInputStream=open_stream)
    monkeypatch.setitem(sys.modules, "sounddevice", fake)
    stream = mic.MicStream(lambda _chunk: None, device=9)
    stream.start()
    assert calls[0]["device"] == 9 and "device" not in calls[1]
    stream.stop()


def test_live_view_uses_selected_camera_index(monkeypatch):
    from jarvis.vision import live_view
    opened = []

    class Capture:
        def __init__(self, index):
            opened.append(index)
        def isOpened(self):
            return True
        def release(self):
            pass

    monkeypatch.setitem(sys.modules, "cv2", SimpleNamespace(VideoCapture=Capture))
    worker = live_view.LiveViewWorker("camera", camera_device=4)
    worker._stop.set()
    worker._camera_loop()
    assert opened == [4]
