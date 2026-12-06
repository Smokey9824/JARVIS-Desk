"""Bounded, thread-safe utterance capture. PCM stays in memory only."""
from __future__ import annotations

import threading
from .mic import BLOCK, SAMPLE_RATE, NoiseGate, rms_level
BLOCK_S = BLOCK / SAMPLE_RATE


class UtteranceRecorder:
    def __init__(self, speech_level: float = 0.08, silence_s: float = 1.1,
                 no_speech_s: float = 6.0, max_s: float = 15.0, min_voiced_s: float = 0.3):
        self.speech_level, self.silence_s = speech_level, silence_s
        self._gate = NoiseGate(speech_level)   # adapts to the microphone; speech_level is the upper limit
        self.no_speech_s, self.max_s = no_speech_s, max_s
        self.min_voiced_s = min_voiced_s
        self._voiced = 0.0
        self._buf = bytearray()
        self._elapsed = 0.0
        self._speech_elapsed = 0.0
        self._silence = 0.0
        self._lock = threading.Lock()
        self.heard_speech = False
        self.done = threading.Event()
        self.reason = ""

    def feed(self, chunk: bytes) -> None:
        with self._lock:
            if self.done.is_set():
                return
            dur = len(chunk) / 2 / SAMPLE_RATE
            self._elapsed += dur
            # Preserve only a short pre-roll while waiting, rather than an
            # unbounded silent buffer during hands-free standby.
            self._buf += chunk
            if not self.heard_speech and len(self._buf) > SAMPLE_RATE * 2:
                del self._buf[:-SAMPLE_RATE * 2]
            level = rms_level(chunk)
            if level >= self._gate.update(level):
                self._voiced += dur
                self._silence = 0.0
                if self._voiced >= self.min_voiced_s:
                    self.heard_speech = True
            else:
                self._silence += dur
                if not self.heard_speech and self._silence > 0.6:
                    self._voiced = 0.0
            if self.heard_speech:
                self._speech_elapsed += dur
            if self.heard_speech and self._silence >= self.silence_s:
                self._finish("silence")
            elif not self.heard_speech and self._elapsed >= self.no_speech_s:
                self._finish("no_speech")
            elif self.heard_speech and self._speech_elapsed >= self.max_s:
                self._finish("max")

    def _finish(self, why: str) -> None:
        self.reason = why
        self.done.set()

    def finish(self) -> bytes:
        with self._lock:
            if not self.done.is_set():
                self._finish("manual")
            data, self._buf = bytes(self._buf), bytearray()
            return data
