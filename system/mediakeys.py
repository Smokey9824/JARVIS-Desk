"""Volume and media transport keys only (play/pause, next, previous, volume up/down/mute).

This is deliberately NOT general keyboard or mouse control: only these six fixed Windows
virtual-key codes can be sent, and nothing can type text, press shortcuts or click.
"""
from __future__ import annotations

import os

KEYS = {"volumemute": 0xAD, "volumedown": 0xAE, "volumeup": 0xAF,
        "nexttrack": 0xB0, "prevtrack": 0xB1, "playpause": 0xB3}
_KEYEVENTF_KEYUP = 0x0002


class MediaKeyError(Exception):
    """User-safe message."""


def press(name: str) -> None:
    code = KEYS.get(str(name).casefold())
    if code is None:
        raise MediaKeyError("Only volume and media keys are supported.")
    if os.name != "nt":
        raise MediaKeyError("Media keys are only supported on Windows.")
    import ctypes
    user32 = ctypes.windll.user32  # type: ignore[attr-defined]
    user32.keybd_event(code, 0, 0, 0)
    user32.keybd_event(code, 0, _KEYEVENTF_KEYUP, 0)
