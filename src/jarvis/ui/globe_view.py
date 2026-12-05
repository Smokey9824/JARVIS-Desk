"""Interactive 3D Earth view; uses public country boundaries and CelesTrak TLE data."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QWidget, QVBoxLayout
try:
    from PySide6.QtWebEngineWidgets import QWebEngineView
except ImportError as exc:  # clear, actionable optional-runtime message
    QWebEngineView = None
    _IMPORT_ERROR = exc

class LiveGlobe(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.view = QWebEngineView(self) if QWebEngineView else None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        if self.view:
            html = Path(__file__).with_name('globe.html').read_text(encoding='utf-8')
            self.view.setHtml(html, QUrl('https://jarvis-globe.local/'))
            layout.addWidget(self.view)
        else:
            from PySide6.QtWidgets import QLabel
            label = QLabel('Interactive Earth requires the PySide6 QtWebEngine component.\nInstall with: pip install PySide6-Addons')
            label.setWordWrap(True)
            label.setStyleSheet('color:#8bdff2;background:#020814;padding:24px')
            layout.addWidget(label)
    def set_satellite_mode(self, value: bool) -> None:
        pass
    def set_reduced_motion(self, value: bool) -> None:
        if self.view:
            self.view.page().runJavaScript(f"if(window.globe)window.globe.controls().autoRotate={'false' if value else 'true'}")
