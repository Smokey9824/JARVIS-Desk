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


# Virtual or loopback inputs that often record pure silence (for example a
# voice changer that is installed but not running). They are skipped when the
# user has not picked a device; an explicit choice in Settings is always kept.
VIRTUAL_HINTS = ("voicemod", "virtual", "vb-audio", "cable output", "stereo mix", "sound mapper",
                 "primary sound capture", "what u hear", "loopback", "steam streaming")
_MIC_HINTS = ("microphone", "mic", "headset", "headphone", "array", "webcam", "usb")


def _first(pair):
    """sounddevice's default.device is an (input, output) pair object, a tuple or a plain int."""
    if pair is None or isinstance(pair, (int, str)):
        return pair
    try:
        return pair[0]
    except (TypeError, IndexError, KeyError):
        return pair


def is_virtual_input(name: str) -> bool:
    low = (name or "").lower()
    return any(h in low for h in VIRTUAL_HINTS)


def resolve_input_device(device: int = -1, exclude: set[int] | frozenset[int] = frozenset()) -> int | None:
    """Pick the input to open. None means "the OS default".

    A saved index is used as is. With "auto" (-1) the OS default is used unless
    it is a virtual device or already found silent; then the best real
    microphone on the same host API is chosen.
    """
    if device >= 0:
        return device
    try:
        import sounddevice as sd
        devices = list(sd.query_devices())
        default = getattr(sd.default, "device", None)
        default = _first(default)
        default = int(default) if default is not None else -1
    except Exception:
        return None
    if not (0 <= default < len(devices)):
        return None
    if default not in exclude and not is_virtual_input(str(devices[default].get("name", ""))):
        return None
    host = devices[default].get("hostapi")
    best, best_score = None, -1
    for i, d in enumerate(devices):
        name = str(d.get("name", ""))
        if (i in exclude or i == default or d.get("max_input_channels", 0) < 1
                or d.get("hostapi") != host or is_virtual_input(name)):
            continue
        score = 1 + sum(h in name.lower() for h in _MIC_HINTS)
        if score > best_score:
            best, best_score = i, score
    return best if best is not None else (None if default not in exclude else -2)


def default_input_index() -> int | None:
    try:
        import sounddevice as sd
        default = getattr(sd.default, "device", None)
        default = _first(default)
        return int(default) if default is not None and int(default) >= 0 else None
    except Exception:
        return None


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


class NoiseGate:
    """Adaptive speech threshold.

    Microphones differ a lot: a quiet headset may never reach a fixed level such as
    0.17, so speech was ignored. The gate follows the background noise (falls fast,
    rises slowly) and treats anything clearly above it as speech. The user's setting
    is only an upper limit.
    """
    MIN_LEVEL = 0.012        # never count near-silence as speech
    FACTOR = 5.0             # speech must be this many times louder than the noise

    def __init__(self, ceiling: float = 0.08):
        self.ceiling = max(self.MIN_LEVEL, float(ceiling))
        self.noise: float | None = None

    def update(self, level: float) -> float:
        """Feed one chunk's level; returns the threshold to use for it."""
        if self.noise is None:
            self.noise = level
        elif level < self.noise:
            self.noise = 0.7 * self.noise + 0.3 * level
        else:
            self.noise = 0.995 * self.noise + 0.005 * level
        return self.threshold

    @property
    def threshold(self) -> float:
        noise = self.noise if self.noise is not None else 0.0
        return min(self.ceiling, max(self.MIN_LEVEL, noise * self.FACTOR))


class MicStream:
    """Starts only when start() is called (after explicit user opt-in) and stops immediately on stop()."""

    def __init__(self, on_chunk: Callable[[bytes], None], on_error: Callable[[str], None] | None = None,
                 device: int = -1, exclude: set[int] | frozenset[int] = frozenset()):
        self._on_chunk, self._on_error = on_chunk, on_error
        self.device = int(device)
        self.exclude = frozenset(exclude)
        self.opened_device: int | None = None   # the index actually opened (None = OS default)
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
            target = resolve_input_device(self.device, self.exclude)
            if target == -2:
                raise MicError("Every microphone sends silence. Unmute your microphone or pick one in Settings > Assistant / Mic.")
            if target is not None:
                kwargs["device"] = target
            self.opened_device = target
            try:
                self._stream = sd.RawInputStream(**kwargs)
                self._stream.start()
            except Exception:
                if "device" not in kwargs:
                    raise
                self.opened_device = None
                # A saved index can disappear after unplugging/reordering. Retry
                # the OS default without changing the persisted selection.
                kwargs.pop("device", None)
                self._stream = sd.RawInputStream(**kwargs)
                self._stream.start()
        except MicError:
            self._stream = None
            raise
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
