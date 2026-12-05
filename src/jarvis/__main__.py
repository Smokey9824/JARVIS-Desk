"""Entry point: python -m jarvis"""
from __future__ import annotations

import sys
import threading


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from .controller import Assistant
    from .system.ollama_startup import STARTUP_MODEL, ensure_ollama_model
    from .ui import theme
    from .ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("JARVIS")
    app.setStyleSheet(theme.QSS)
    # Warm Ollama in the background so local inference is ready without delaying the HUD.
    threading.Thread(target=ensure_ollama_model, kwargs={"model": STARTUP_MODEL}, daemon=True, name="ollama-startup").start()
    win = MainWindow(Assistant())
    if win.a.settings.start_fullscreen:
        win.showFullScreen()
    else:
        win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
