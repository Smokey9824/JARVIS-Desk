"""Quiet microphones: speech far below a fixed threshold (e.g. 0.17) must still be heard."""
import numpy as np

from jarvis.audio.capture import UtteranceRecorder
from jarvis.audio.mic import BLOCK, NoiseGate


def chunk(level: float) -> bytes:
    # rms_level = rms/32768*6, so rms = level*32768/6
    amp = level * 32768 / 6 * np.sqrt(2)
    t = np.arange(BLOCK)
    return (np.sin(t / 10) * amp).astype(np.int16).tobytes()


def test_gate_follows_the_noise_and_respects_the_ceiling():
    gate = NoiseGate(0.17)
    for _ in range(30):
        gate.update(0.0004)                  # this user's measured background
    assert NoiseGate.MIN_LEVEL <= gate.threshold < 0.02
    loud = NoiseGate(0.08)
    for _ in range(30):
        loud.update(0.5)                     # a very noisy room never pushes it above the setting
    assert loud.threshold == 0.08


def test_quiet_speech_is_recorded_even_with_a_high_setting():
    rec = UtteranceRecorder(speech_level=0.17)
    for _ in range(10):
        rec.feed(chunk(0.0004))              # silence first
    for _ in range(12):
        rec.feed(chunk(0.05))                # quiet speech, about 1 s (well under 0.17)
    assert rec.heard_speech
    for _ in range(20):
        rec.feed(chunk(0.0004))              # then silence ends the sentence
    assert rec.done.is_set() and rec.reason == "silence"


def test_background_noise_alone_is_not_speech():
    rec = UtteranceRecorder(speech_level=0.08, no_speech_s=2.0)
    for _ in range(30):
        rec.feed(chunk(0.005))
    assert not rec.heard_speech
