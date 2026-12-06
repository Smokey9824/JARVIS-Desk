"""'Jarvis, what time is it' in one breath: the words after the name must not be lost."""
from jarvis.audio.wake import PREROLL_S, WakeDetector


def test_divert_returns_recent_audio_and_forwards_live_audio_without_gap():
    det = WakeDetector(lambda: None)
    for i in range(5):
        det.feed(bytes([i]) * 100)
    det.pause(True)                       # detection pauses it; audio is still kept
    det.feed(b"\x09" * 100)
    got = []
    pre = det.divert(got.append)
    assert pre == b"".join(bytes([i]) * 100 for i in range(5)) + b"\x09" * 100
    det.feed(b"\x07" * 10)
    assert got == [b"\x07" * 10]
    det.pause(False)                      # back to standby stops forwarding
    det.feed(b"\x01" * 10)
    assert got == [b"\x07" * 10]


def test_recent_audio_is_bounded():
    det = WakeDetector(lambda: None)
    chunk = b"\x00" * 3200                # 0.1 s
    for _ in range(100):
        det.feed(chunk)
    assert len(det.divert(lambda c: None)) <= (PREROLL_S + 0.1) * 32000
