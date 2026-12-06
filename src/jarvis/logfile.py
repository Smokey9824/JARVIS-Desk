r"""A small activity log on disk (%APPDATA%\JARVIS\jarvis.log) for troubleshooting.

It holds what the Activity panel shows, never audio, keys or message contents
beyond what the panel already displays. Capped at about 1 MB (one backup kept).
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

MAX_BYTES = 1_000_000
_lock = threading.Lock()


def log_path() -> Path:
    from .config import config_dir
    return config_dir() / "jarvis.log"


def write(level: str, text: str) -> None:
    try:
        path = log_path()
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{level}] {text}\n"
        with _lock:
            if path.exists() and path.stat().st_size > MAX_BYTES:
                path.replace(path.with_suffix(".log.1"))
            with path.open("a", encoding="utf-8") as f:
                f.write(line)
    except OSError:
        pass
