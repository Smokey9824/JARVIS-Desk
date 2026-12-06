"""Local OS speech output; no network and no audio files. Optional pyttsx3 backend."""
from __future__ import annotations

import threading
import time


def speak(text: str, cancel: threading.Event, started=lambda: None) -> None:
    # SAPI voices on Windows require COM initialisation in each worker thread.
    com = None
    try:
        import ctypes
        if hasattr(ctypes, "windll"):
            com = ctypes.windll.ole32
            com.CoInitialize(None)
        import pyttsx3
        engine = pyttsx3.init()
        engine.setProperty("rate", 185)
        engine.say(text[:6000])
        started()
        engine.startLoop(False)
        try:
            while engine.isBusy() and not cancel.is_set():
                engine.iterate()
                time.sleep(0.02)
            if cancel.is_set():
                engine.stop()
        finally:
            engine.endLoop()
    finally:
        if com:
            com.CoUninitialize()
