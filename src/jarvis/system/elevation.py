"""Run JARVIS as administrator without a UAC prompt on every launch.

Windows asks for UAC each time an app starts elevated, unless it is started by a
scheduled task set to "Run with highest privileges". So:

* First launch (not admin, no task yet): JARVIS asks for UAC once and restarts
  elevated with --elevated; the elevated copy registers the task.
* Later launches (not admin, task exists): JARVIS starts the task, which runs
  JARVIS as administrator with no prompt, and the non-admin copy exits.

Only for the packaged EXE on Windows. Turn off in Settings ("Run as administrator").
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

TASK_NAME = "JARVIS Desk (admin)"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
ELEVATED_FLAG = "--elevated"


def is_admin() -> bool:
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _schtasks(*args: str, timeout: float = 15.0) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *args], capture_output=True, text=True, timeout=timeout,
                          stdin=subprocess.DEVNULL, creationflags=NO_WINDOW)


def task_command() -> str | None:
    """The EXE the admin task starts, or None if there is no task."""
    try:
        result = _schtasks("/Query", "/TN", TASK_NAME, "/XML")
    except Exception:
        return None
    if result.returncode != 0:
        return None
    match = re.search(r"<Command>(.*?)</Command>", result.stdout, re.S)
    return match.group(1).strip().strip('"') if match else None


def register_task(exe: str) -> bool:
    """Create (or update) the task. Needs admin rights."""
    try:
        result = _schtasks("/Create", "/F", "/TN", TASK_NAME, "/TR", f'"{exe}"', "/SC", "ONCE",
                           "/ST", "00:00", "/RL", "HIGHEST", "/IT")
        return result.returncode == 0
    except Exception:
        return False


def remove_task() -> None:
    try:
        _schtasks("/Delete", "/TN", TASK_NAME, "/F")
    except Exception:
        pass


def _same(a: str | None, b: str) -> bool:
    try:
        return a is not None and Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def _relaunch_elevated(exe: str) -> bool:
    """Show the UAC prompt once. True if an elevated copy was started."""
    try:
        import ctypes
        return int(ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, ELEVATED_FLAG, None, 1)) > 32
    except Exception:
        return False


def ensure_admin(enabled: bool = True) -> bool:
    """Return True to keep running in this process, False if an elevated copy took over."""
    if sys.platform != "win32" or not getattr(sys, "frozen", False) or not enabled:
        return True
    exe = sys.executable
    if is_admin():
        if not _same(task_command(), exe):      # first elevated run, or the app was moved
            register_task(exe)
        return True
    if ELEVATED_FLAG in sys.argv:               # UAC was declined or failed: run normally
        return True
    if _same(task_command(), exe):
        try:
            if _schtasks("/Run", "/TN", TASK_NAME).returncode == 0:
                return False
        except Exception:
            pass
    return not _relaunch_elevated(exe)


def disable() -> None:
    """Called when the user turns the option off (needs admin to delete the task)."""
    if os.name == "nt":
        remove_task()
