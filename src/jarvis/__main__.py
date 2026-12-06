"""Entry point: python -m jarvis"""
from __future__ import annotations

import sys
import threading
from pathlib import Path

ICON_PATH = Path(__file__).resolve().parent / "ui" / "ICON.ico"


def _hide_child_consoles() -> None:
    """Start console tools (gh, ollama, powershell...) without flashing CMD windows.

    Applies to every subprocess the app or its libraries start without explicit
    creationflags; calls that set their own flags are left untouched.
    """
    import subprocess

    if getattr(subprocess.Popen, "_jarvis_no_window", False):
        return
    original_init = subprocess.Popen.__init__
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    def __init__(self, *args, **kwargs):
        if not kwargs.get("creationflags"):
            kwargs["creationflags"] = no_window
        original_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = __init__
    subprocess.Popen._jarvis_no_window = True


def main() -> int:
    from .config import Settings
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from .controller import Assistant
    from .system.ollama_startup import ensure_ollama_model
    from .ui import theme
    from .ui.main_window import MainWindow
    from .ui.setup_wizard import run_setup_if_needed

    if sys.platform == "win32":
        _hide_child_consoles()
        # Run as administrator: one UAC prompt the first time, then silently via a scheduled task.
        from .system.elevation import ensure_admin
        if not ensure_admin(getattr(Settings.load(), "run_as_admin", True)):
            return 0
        # Own taskbar identity, so Windows shows the JARVIS icon instead of Python's.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("JARVIS.Desk")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("JARVIS")
    if ICON_PATH.is_file():
        app.setWindowIcon(QIcon(str(ICON_PATH)))
    app.setStyleSheet(theme.QSS)
    # First launch: terms, provider, keys, microphone and voice. Exiting the wizard exits JARVIS.
    if not run_setup_if_needed():
        return 0
    settings = Settings.load()
    if settings.chat_provider == "ollama" and settings.text_model.strip():
        # Warm Ollama in the background so local inference is ready without delaying the HUD.
        threading.Thread(target=ensure_ollama_model, kwargs={"model": settings.text_model.strip()},
                         daemon=True, name="ollama-startup").start()
    win = MainWindow(Assistant())
    if win.a.settings.start_fullscreen:
        win.showFullScreen()
    else:
        win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
