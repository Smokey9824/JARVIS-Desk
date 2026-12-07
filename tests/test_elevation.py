"""Run as administrator: one UAC prompt, then a highest-privileges scheduled task (no prompts)."""
import sys

import pytest

from jarvis.system import elevation


@pytest.fixture
def frozen(monkeypatch, tmp_path):
    exe = tmp_path / "JARVIS.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.setattr(sys, "argv", [str(exe)])
    calls = {"uac": 0, "register": [], "run": 0}
    monkeypatch.setattr(elevation, "_relaunch_elevated", lambda e: calls.__setitem__("uac", calls["uac"] + 1) or True)
    monkeypatch.setattr(elevation, "register_task", lambda e: calls["register"].append(e) or True)
    return str(exe), calls, monkeypatch


def test_source_runs_are_never_elevated(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert elevation.ensure_admin(True) is True


def test_first_launch_asks_uac_once(frozen):
    exe, calls, mp = frozen
    mp.setattr(elevation, "is_admin", lambda: False)
    mp.setattr(elevation, "task_command", lambda: None)
    assert elevation.ensure_admin(True) is False and calls["uac"] == 1


def test_elevated_copy_registers_the_task(frozen):
    exe, calls, mp = frozen
    mp.setattr(elevation, "is_admin", lambda: True)
    mp.setattr(elevation, "task_command", lambda: None)
    assert elevation.ensure_admin(True) is True and calls["register"] == [exe]


def test_later_launches_use_the_task_without_uac(frozen):
    exe, calls, mp = frozen
    mp.setattr(elevation, "is_admin", lambda: False)
    mp.setattr(elevation, "task_command", lambda: exe)
    ran = []
    mp.setattr(elevation, "_schtasks", lambda *a, **k: ran.append(a) or type("R", (), {"returncode": 0})())
    assert elevation.ensure_admin(True) is False
    assert ran[0][:1] == ("/Run",) and calls["uac"] == 0


def test_declined_uac_or_option_off_keeps_running(frozen):
    exe, calls, mp = frozen
    mp.setattr(elevation, "is_admin", lambda: False)
    mp.setattr(elevation, "task_command", lambda: None)
    assert elevation.ensure_admin(False) is True and calls["uac"] == 0
    mp.setattr(sys, "argv", [exe, elevation.ELEVATED_FLAG])
    assert elevation.ensure_admin(True) is True and calls["uac"] == 0
