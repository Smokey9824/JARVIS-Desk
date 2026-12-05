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
from pathlib import Path
from typing import Callable

THRESHOLD = 0.5
FRAME = 1280
VOSK_MODEL = "vosk-model-small-en-us-0.15"
MODEL_URL = f"https://alphacephei.com/vosk/models/{VOSK_MODEL}.zip"
WAKE_RE = re.compile(r"\b(?:hi|hey|hello)\s+jarvis\b|\bwake\s+up\b", re.I)


def wake_available(backend: str = "auto") -> tuple[bool, str]:
    if backend in ("auto", "vosk") and importlib.util.find_spec("vosk"):
        return True, ""
    if backend in ("auto", "openwakeword") and importlib.util.find_spec("openwakeword") and importlib.util.find_spec("onnxruntime"):
        return True, ""
    return False, "Wake detection needs vosk. Run scripts\\install-voice.bat, then restart JARVIS."


_NAME = (r"(?:jarvis|jarvas|jarviss|ג['׳’]?א?ר(?:ו?ו)?(?:ב|וי|י|בי)ס)")
_PREFIX_RE = re.compile(
    rf"^[\s\W]*(?:(?:hey|hi|hello|ok|okay|yo|היי|הי|שלום|אוקיי|הלו)[\s,]+)?{_NAME}\b[\s,.:!?\-–]*", re.I)


def strip_name_prefix(text: str) -> str | None:
    """Return the request after a leading 'Jarvis' (optionally 'hey/hi Jarvis'); None if it does not start with the name."""
    m = _PREFIX_RE.match(text or "")
    return (text[m.end():].strip() if m else None)


def matches_wake(text: str) -> bool:
    return bool(WAKE_RE.search(text or ""))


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
                 speech_level: float = 0.08):
        self._on_wake = on_wake
        self.backend = backend
        self.model_path = model_path
        # Match the recorder's normalized RMS scale; quiet breathing/background hum is ignored.
        self.speech_level = max(0.001, min(1.0, float(speech_level)))
        self._q: queue.Queue[bytes] = queue.Queue(maxsize=50)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._paused = threading.Event()
        self._model = None
        self._recognizer = None
        self._last_wake = 0.0
        self._reset = threading.Event()

    def load(self) -> None:
        if self.backend in ("auto", "vosk") and importlib.util.find_spec("vosk"):
            from vosk import Model, KaldiRecognizer, SetLogLevel
            SetLogLevel(-1)
            self._model = Model(str(_vosk_path(self.model_path)))
            self._recognizer = KaldiRecognizer(self._model, 16000,
                json.dumps(["hi jarvis", "hey jarvis", "hello jarvis", "wake up", "[unk]"]))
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
        self._reset.set()
        while not self._q.empty():
            try:
                self._q.get_nowait()
            except queue.Empty:
                break

    def feed(self, pcm: bytes) -> None:
        if self._stop.is_set() or self._paused.is_set():
            return
        try:
            self._q.put_nowait(pcm)
        except queue.Full:
            pass

    def _run(self):
        import numpy as np
        buf = b""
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
                if rms_level(frame) < self.speech_level:
                    if self._recognizer:
                        self._recognizer.Reset()
                    elif hasattr(self._model, "reset"):
                        self._model.reset()
                    continue
                if self._recognizer:
                    final = self._recognizer.AcceptWaveform(frame)
                    data = json.loads(self._recognizer.Result() if final else self._recognizer.PartialResult())
                    found = matches_wake(data.get("text", data.get("partial", "")))
                else:
                    scores = self._model.predict(np.frombuffer(frame, dtype=np.int16))
                    found = any(k.startswith("hey_jarvis") and v >= THRESHOLD for k, v in scores.items())
                if found and time.monotonic() - self._last_wake >= 2:
                    self._last_wake = time.monotonic()
                    self.pause(True)
                    buf = b""
                    self._on_wake()
                    break
