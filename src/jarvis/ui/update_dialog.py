"""'Update available' window: Update now, or Remind me later (asks again next launch)."""
from __future__ import annotations

import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QTextBrowser, QVBoxLayout)

from ..system import updater
from ..version import __version__


class _Bridge(QObject):
    found = Signal(object)
    progress = Signal(int, int)
    finished = Signal(object, str)      # installer path or None, error text


class UpdateDialog(QDialog):
    def __init__(self, info: updater.UpdateInfo, parent=None):
        super().__init__(parent)
        self.info = info
        self._cancel = threading.Event()
        self._bridge = _Bridge()
        self._bridge.progress.connect(self._on_progress)
        self._bridge.finished.connect(self._on_finished)
        self.setWindowTitle("JARVIS update")
        self.setMinimumWidth(480)
        layout = QVBoxLayout(self)
        title = QLabel(f"<b>Update available: version {info.version}</b> (you have {__version__})."
                       "<br>Installing it is recommended.")
        title.setWordWrap(True)
        layout.addWidget(title)
        if info.notes:
            notes = QTextBrowser()
            notes.setMarkdown(info.notes)
            notes.setOpenExternalLinks(True)
            notes.setMaximumHeight(220)
            layout.addWidget(notes)
        self.status = QLabel("Your settings, memory and API keys are kept.")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.hide()
        layout.addWidget(self.bar)
        row = QHBoxLayout()
        row.addStretch(1)
        self.later = QPushButton("Remind me later")
        self.later.clicked.connect(self.reject)
        self.update_btn = QPushButton("Update now" if info.sha256 else "Open download page")
        self.update_btn.setDefault(True)
        self.update_btn.clicked.connect(self._update)
        row.addWidget(self.later)
        row.addWidget(self.update_btn)
        layout.addLayout(row)

    def _update(self) -> None:
        if not self.info.sha256:
            QDesktopServices.openUrl(QUrl(self.info.page_url))
            self.accept()
            return
        self.update_btn.setEnabled(False)
        self.later.setText("Cancel")
        self.bar.show()
        self.status.setText("Downloading the update...")
        threading.Thread(target=self._download, daemon=True, name="update-download").start()

    def _download(self) -> None:
        try:
            path = updater.download(self.info, progress=lambda d, t: self._bridge.progress.emit(d, t),
                                    cancel=self._cancel)
            self._bridge.finished.emit(path, "")
        except updater.UpdateError as exc:
            self._bridge.finished.emit(None, str(exc))
        except Exception:
            self._bridge.finished.emit(None, "The update could not be downloaded.")

    def _on_progress(self, done: int, total: int) -> None:
        if total > 0:
            self.bar.setRange(0, 1000)
            self.bar.setValue(int(done * 1000 / total))
        else:
            self.bar.setRange(0, 0)

    def _on_finished(self, path, error: str) -> None:
        if self._cancel.is_set():
            return
        if path is None:
            self.status.setText(error + " You can try again next time JARVIS starts.")
            self.update_btn.setEnabled(True)
            self.update_btn.setText("Open download page")
            self.info.sha256 = ""
            self.later.setText("Close")
            self.bar.hide()
            return
        self.status.setText("Installing. JARVIS will close and open again in a moment...")
        try:
            updater.run_installer(path)
        except OSError:
            self.status.setText("The installer could not start. Open the download page instead.")
            self.info.sha256 = ""
            self.update_btn.setText("Open download page")
            self.update_btn.setEnabled(True)
            return
        QTimer.singleShot(800, QApplication.quit)

    def reject(self) -> None:
        self._cancel.set()
        super().reject()


def check_in_background(parent, enabled: bool) -> None:
    """Ask GitHub once, off the UI thread; show the window only when a newer version exists."""
    if not enabled or not getattr(sys, "frozen", False):
        return
    bridge = _Bridge(parent)

    def show(info) -> None:
        if info is not None:
            UpdateDialog(info, parent).open()

    bridge.found.connect(show, Qt.QueuedConnection)
    threading.Thread(target=lambda: bridge.found.emit(updater.check()), daemon=True, name="update-check").start()
