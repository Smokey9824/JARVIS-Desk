"""Explicitly enabled, offline Hi/Hey Jarvis/WAKE UP detection.

Vosk recognises the literal phrases; optional openWakeWord recognises Hey Jarvis.
Audio is never uploaded here. A model is downloaded once when WAKE is enabled.
"""
from __future__ import annotations

import importlib.util
import json
import queue
import re
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

THRESHOLD = 0.5
FRAME = 1280
VOSK_MODEL = "vosk-model-small-en-us-0.15"
MODEL_URL = f"https://alphacephei.com/vosk/models/{VOSK_MODEL}.zip"
WAKE_RE = re.compile(r"\b(?:hi|hey|hello)\s+jarvis\b|\bwake\s+up\b", re.I)
NAME_RE = re.compile(r"\bjarvis\b", re.I)
# Wake detection ignores frames below this normalized level, but only after a
# short quiet spell, so the gaps between syllables don't reset recognition.
WAKE_LEVEL_CAP = 0.06
QUIET_RESET_S = 1.0
# Raw audio kept from just before the wake word, so "Jarvis, what time is it"
# said in one breath is captured in full.
PREROLL_S = 3.0


def wake_available(backend: str = "auto") -> tuple[bool, str]:
    if backend in ("auto", "vosk") and importlib.util.find_spec("vosk"):
        return True, ""
    if backend in ("auto", "openwakeword") and importlib.util.find_spec("openwakeword") and importlib.util.find_spec("onnxruntime"):
        return True, ""
    return False, "Wake detection needs vosk. Run install-voice.bat, then restart JARVIS."


_NAME = (r"(?:jarvis|jarvas|jarviss|ג['׳’]?א?ר(?:ו?ו)?(?:ב|וי|י|בי)ס)")
_PREFIX_RE = re.compile(
    rf"^[\s\W]*(?:(?:hey|hi|hello|ok|okay|yo|היי|הי|שלום|אוקיי|הלו)[\s,]+)?{_NAME}\b[\s,.:!?\-–]*", re.I)


def strip_name_prefix(text: str) -> str | None:
    """Return the request after a leading 'Jarvis' (optionally 'hey/hi Jarvis'); None if it does not start with the name."""
    m = _PREFIX_RE.match(text or "")
    return (text[m.end():].strip() if m else None)


def matches_wake(text: str, name_only: bool = False) -> bool:
    """True for Hi/Hey/Hello Jarvis or WAKE UP; with name_only, a plain "Jarvis" also counts."""
    return bool(WAKE_RE.search(text or "") or (name_only and NAME_RE.search(text or "")))


def _vosk_path(custom: str = "") -> Path:
    if custom:
        p = Path(custom).expanduser()
        if not (p / "am" / "final.mdl").is_file():
            raise RuntimeError("The selected Vosk folder is not a valid model folder.")
        return p
    from ..config import config_dir
    root = config_dir() / "models"
    target = root / VOSK_MODEL
    if (target / "am" / "final.mdl").is_file():
        return target
    import tempfile
    import zipfile
    import httpx
    root.mkdir(parents=True, exist_ok=True)
    # Fixed official model URL; bounded download and traversal-safe extraction.
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        archive = Path(tmp) / "wake.zip"
        total = 0
        with httpx.stream("GET", MODEL_URL, timeout=120, follow_redirects=True) as resp:
            resp.raise_for_status()
            with archive.open("wb") as f:
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > 100_000_000:
                        raise RuntimeError("The wake model download exceeded its size limit.")
                    f.write(chunk)
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                dest = (root / info.filename).resolve()
                if root.resolve() not in dest.parents or info.file_size > 100_000_000:
                    raise RuntimeError("Invalid wake model archive.")
            if sum(i.file_size for i in z.infolist()) > 200_000_000:
                raise RuntimeError("The wake model archive is too large.")
            z.extractall(root)
    if not (target / "am" / "final.mdl").is_file():
        raise RuntimeError("Wake model download was incomplete; try enabling WAKE again.")
    return target


class WakeDetector:
    def __init__(self, on_wake: Callable[[], None], backend: str = "auto", model_path: str = "",
                 speech_level: float = 0.08, name_only: bool = True):
        self._on_wake = on_wake
        self.name_only = bool(name_only)
        self.backend = backend
        self.model_path = model_path
        # Match the recorder's normalized RMS scale; quiet breathing/background hum is ignored.
        self.speech_level = max(0.001, min(WAKE_LEVEL_CAP, float(speech_level)))
        self._q: queue.Queue[bytes] = queue.Queue(maxsize=50)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._model = None
        self._recognizer = None
        self._last_wake = 0.0
        self._reset = threading.Event()
        self._recent: deque[bytes] = deque()
        self._recent_bytes = 0
        self._divert: Callable[[bytes], None] | None = None
        self._lock = threading.Lock()
        from .mic import NoiseGate
        self._gate = NoiseGate(self.speech_level)   # adapts to quiet microphones

    def load(self) -> None:
        if self.backend in ("auto", "vosk") and importlib.util.find_spec("vosk"):
            from vosk import Model, KaldiRecognizer, SetLogLevel
            SetLogLevel(-1)
            self._model = Model(str(_vosk_path(self.model_path)))
            self._recognizer = KaldiRecognizer(self._model, 16000,
                json.dumps(["hi jarvis", "hey jarvis", "hello jarvis", "wake up"]
                           + (["jarvis"] if self.name_only else []) + ["[unk]"]))
            self.backend = "vosk"
        else:
            import openwakeword
            from openwakeword.model import Model
            try:
                self._model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
            except Exception:
                openwakeword.utils.download_models(["hey_jarvis"])
                self._model = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
            self.backend = "openwakeword"

    def start(self) -> None:
        self._stop.clear()
        self._paused.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="wake-detector")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def pause(self, value: bool) -> None:
        self._paused.set() if value else self._paused.clear()
        if not value:
            self.divert(None)
        self._reset.set()
        while not self._q.empty():
            try:
                self._q.get_nowait()
            except queue.Empty:
                break

    def feed(self, pcm: bytes) -> None:
        with self._lock:
            if self._divert is not None:
                self._divert(pcm)
                return
            if self._stop.is_set():
                return
            # Always keep the latest few seconds (also right after a detection,
            # before the controller takes over), so nothing said is lost.
            self._recent.append(pcm)
            self._recent_bytes += len(pcm)
            while self._recent and self._recent_bytes - len(self._recent[0]) >= PREROLL_S * 16000 * 2:
                self._recent_bytes -= len(self._recent.popleft())
            if self._paused.is_set():
                return
            try:
                self._q.put_nowait(pcm)
            except queue.Full:
                pass

    def divert(self, sink: Callable[[bytes], None] | None) -> bytes:
        """Send live audio to ``sink`` instead of the recognizer, with no gap.

        Returns the audio heard just before (it includes the wake word and whatever
        followed it that the recognizer has not processed yet). ``None`` stops it.
        """
        with self._lock:
            self._divert = sink
            recent = b"".join(self._recent)
            self._recent.clear()
            self._recent_bytes = 0
            return recent if sink is not None else b""

    @property
    def noise_level(self) -> float | None:
        return self._gate.noise

    def _run(self):
        import numpy as np
        buf = b""
        quiet = 0.0
        frame_s = FRAME / 16000
        stats_at, loudest, heard = time.monotonic(), 0.0, ""
        while not self._stop.is_set():
            try:
                chunk = self._q.get(timeout=0.3)
            except queue.Empty:
                continue
            if self._paused.is_set():
                buf = b""
                continue
            if self._reset.is_set():
                self._reset.clear()
                buf = b""
                if self._recognizer:
                    self._recognizer.Reset()
                elif hasattr(self._model, "reset"):
                    self._model.reset()
            buf += chunk
            while len(buf) >= FRAME * 2 and not self._paused.is_set():
                frame, buf = buf[:FRAME * 2], buf[FRAME * 2:]
                from .mic import rms_level
                level = rms_level(frame)
                loudest = max(loudest, level)
                if time.monotonic() - stats_at >= 30:   # troubleshooting line in jarvis.log
                    from .. import logfile
                    logfile.write("mic", f"wake: loudest {loudest:.3f}, threshold {self._gate.threshold:.3f}, "
                                         f"noise {self._gate.noise or 0:.4f}, recognized '{heard}'")
                    stats_at, loudest, heard = time.monotonic(), 0.0, ""
                if level < self._gate.update(level):
                    quiet += frame_s
                    if quiet >= QUIET_RESET_S:
                        if quiet - frame_s < QUIET_RESET_S:   # reset once per quiet spell
                            if self._recognizer:
                                self._recognizer.Reset()
                            elif hasattr(self._model, "reset"):
                                self._model.reset()
                        continue
                    # a short pause inside a phrase: keep feeding the recognizer
                else:
                    quiet = 0.0
                if self._recognizer:
                    final = self._recognizer.AcceptWaveform(frame)
                    data = json.loads(self._recognizer.Result() if final else self._recognizer.PartialResult())
                    said = data.get("text", data.get("partial", ""))
                    if final and said:
                        heard = (heard + " | " + said)[-120:]
                    found = matches_wake(said, self.name_only)
                else:
                    scores = self._model.predict(np.frombuffer(frame, dtype=np.int16))
                    found = any(k.startswith("hey_jarvis") and v >= THRESHOLD for k, v in scores.items())
                if found and time.monotonic() - self._last_wake >= 2:
                    self._last_wake = time.monotonic()
                    self.pause(True)
                    buf = b""
                    self._on_wake()
                    break
