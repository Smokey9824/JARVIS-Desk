"""Microphone capture (16 kHz mono int16). Audio lives in memory only: never written to disk or logs."""
from __future__ import annotations

import io
import wave
from typing import Callable

SAMPLE_RATE = 16000
BLOCK = 1280  # 80 ms


class MicError(Exception):
    """User-safe microphone problem."""


def input_available() -> bool:
    try:
        import sounddevice as sd

        return any(d.get("max_input_channels", 0) > 0 for d in sd.query_devices())
    except Exception:
        return False


def pcm_to_wav(pcm: bytes, rate: int = SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return buf.getvalue()


def rms_level(pcm: bytes) -> float:
    """0..1 loudness for the level meter."""
    import numpy as np

    if not pcm:
        return 0.0
    a = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    return float(min(1.0, (np.sqrt(np.mean(a * a)) / 32768.0) * 6))


class MicStream:
    """Starts only when start() is called (after explicit user opt-in) and stops immediately on stop()."""

    def __init__(self, on_chunk: Callable[[bytes], None], on_error: Callable[[str], None] | None = None,
                 device: int = -1):
        self._on_chunk, self._on_error = on_chunk, on_error
        self.device = int(device)
        self._stream = None

    @property
    def active(self) -> bool:
        return self._stream is not None

    @property
    def healthy(self) -> bool:
        """False if a stream was opened but the device stopped (e.g. unplugged)."""
        s = self._stream
        try:
            return s is not None and bool(s.active)
        except Exception:
            return False

    def start(self) -> None:
        if self._stream is not None:
            return
        try:
            import sounddevice as sd
        except Exception:
            raise MicError("Audio support is not installed (sounddevice).")
        if not input_available():
            raise MicError("No microphone was found. Connect one and try again.")

        def cb(indata, frames, t, status):
            if status and status.input_overflow:
                return
            self._on_chunk(bytes(indata))

        try:
            kwargs = dict(samplerate=SAMPLE_RATE, channels=1, dtype="int16", blocksize=BLOCK, callback=cb)
            if self.device >= 0:
                kwargs["device"] = self.device
            try:
                self._stream = sd.RawInputStream(**kwargs)
                self._stream.start()
            except Exception:
                if self.device < 0:
                    raise
                # A saved index can disappear after unplugging/reordering. Retry
                # the OS default without changing the persisted selection.
                kwargs.pop("device", None)
                self._stream = sd.RawInputStream(**kwargs)
                self._stream.start()
        except Exception as exc:
            self._stream = None
            msg = str(exc).lower()
            if "denied" in msg or "permission" in msg or "access" in msg:
                raise MicError("Microphone access was denied. Allow it in Windows Settings > Privacy > Microphone, then retry.")
            raise MicError("Could not open the microphone. Check that it is connected and not in use.")

    def stop(self) -> None:
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.abort()
                s.close()
            except Exception:
                pass
