"""JARVIS main window: telemetry columns, central orb + console, activity log. Responsive and keyboard friendly."""
from __future__ import annotations

import html
import os
import threading
import time

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QThread, QTimer, Qt, QUrl
from PySide6.QtGui import QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
                               QDialog, QMessageBox, QProgressBar, QPushButton, QScrollArea, QSizePolicy,
                               QStackedWidget, QTextBrowser, QVBoxLayout, QWidget)

from ..controller import Assistant
from ..system.monitor import Snapshot, fmt_bytes, fmt_rate
from ..vision.live_view import Frame, LiveViewWorker
from . import theme
from .settings_dialog import SettingsDialog
from .widgets import (BootOverlay, CoreBars, EarthGlobe, Gauge, Graph, HudBackground, KV, Panel, Reactor, RingButton,
                      STATE_COLORS, STATE_LABELS, SpeechWave)

NA = "Unavailable"
ROLE_STYLE = {
    "user": ("YOU", theme.CYAN),
    "assistant": ("JARVIS", "#ffffff"),
    "system": ("SYSTEM", theme.WARN),
}
LOG_COLORS = {"info": theme.MUTED, "ok": theme.OK, "warn": theme.WARN, "error": theme.ERR}
MIC_TEXT = {
    "off": ("MIC OFF", theme.MUTED),
    "converse": ("CONVERSATION · MIC OPEN", theme.WARN),
    "control": ("PC CONTROL · ESC TO STOP", theme.ERR),
    "ptt": ("RECORDING · MIC OPEN", theme.ERR),
    "command": ("AWAKE · LISTENING FOR COMMAND", theme.WARN),
    "wake": ("WAKE STANDBY · LOCAL LISTENING", theme.TEAL),
}
NARROW, VERY_NARROW = 1120, 820


class _ConsoleLayout(QVBoxLayout):
    """QScrollArea treats heightForWidth as a minimum; don't lock in size hints."""

    def heightForWidth(self, width: int) -> int:
        margins = self.contentsMargins()
        available = max(1, width - margins.left() - margins.right())
        heights = []
        for i in range(self.count()):
            item = self.itemAt(i)
            if item.isEmpty():
                continue
            height = item.minimumSize().height()
            if item.hasHeightForWidth():
                height = max(height, item.heightForWidth(available))
            heights.append(height)
        return margins.top() + margins.bottom() + sum(heights) + max(0, len(heights) - 1) * max(0, self.spacing())


def _scroll(widget: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QScrollArea.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidget(widget)
    widget.setObjectName("transparent")
    return sa


class PreviewDialog(QDialog):
    """A deliberately plain, local-only frame surface with an explicit stop button."""

    def __init__(self, mode: str, parent=None):
        super().__init__(parent)
        self.latest_image: QImage | None = None
        self.setWindowTitle(f"JARVIS — {mode.upper()} preview (local only)")
        self.setMinimumSize(480, 320)
        lay = QVBoxLayout(self)
        self.image = QLabel("Starting local preview…")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumSize(420, 260)
        self.image.setStyleSheet("background:#050b12; color:#8aa0b5;")
        self.image.setAccessibleName(f"{mode} live preview")
        lay.addWidget(self.image, 1)
        self.status = QLabel("Frames stay on this PC and are not sent anywhere.")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.analyze = QPushButton("ANALYZE CAMERA / WHAT IS THIS")
        self.analyze.setAccessibleName("Analyze latest camera frame")
        self.analyze.setToolTip("Send one latest local frame to the selected vision provider; frames are not saved.")
        self.analyze.setVisible(mode == "camera")
        lay.addWidget(self.analyze)
        self.stop = QPushButton("STOP PREVIEW (Esc)")
        self.stop.setObjectName("danger")
        lay.addWidget(self.stop)

    def set_frame(self, frame: Frame) -> None:
        if frame.source == "camera":
            self.latest_image = frame.image.copy()
        pix = QPixmap.fromImage(frame.image)
        self.image.setPixmap(pix.scaled(self.image.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))


class NewsDialog(QDialog):
    """Compact, source-attributed headline panel inspired by the supplied HUD reference."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("JARVIS // LIVE NEWS")
        self.setMinimumSize(560, 520)
        self.resize(700, 650)
        root = QVBoxLayout(self)
        head = QHBoxLayout()
        title = QLabel("TOP STORIES")
        title.setObjectName("big")
        head.addWidget(title)
        head.addStretch(1)
        self.stamp = QLabel("LIVE RSS")
        self.stamp.setObjectName("mono")
        head.addWidget(self.stamp)
        root.addLayout(head)
        self.tabs = QLabel("WORLD  ·  TOP HEADLINES")
        self.tabs.setObjectName("chip")
        root.addWidget(self.tabs)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.body = QWidget()
        self.items_layout = QVBoxLayout(self.body)
        self.items_layout.setSpacing(10)
        self.scroll.setWidget(self.body)
        root.addWidget(self.scroll, 1)
        self.set_news({"items": [], "error": "Connecting to the news feed…", "feed": ""})

    def set_news(self, result):
        while self.items_layout.count():
            item = self.items_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.stamp.setText(time.strftime("UPDATED %H:%M:%S"))
        self.tabs.setText("WORLD  ·  TOP HEADLINES  ·  " + html.escape(result.get("feed", "LIVE")))
        if not result.get("items"):
            message = QLabel(html.escape(result.get("error", "No headlines available.")))
            message.setWordWrap(True)
            message.setObjectName("error")
            self.items_layout.addWidget(message)
            self.items_layout.addStretch(1)
            return
        for index, entry in enumerate(result["items"], 1):
            card = QWidget()
            card.setStyleSheet("QWidget { background: rgba(7,21,34,220); border: 1px solid #1d4054; border-radius: 8px; }")
            layout = QVBoxLayout(card)
            # Headlines are intentionally display-only.  Opening their source
            # must never launch the system browser from the JARVIS news panel.
            link = QLabel(f'<b>{index:02d}  {html.escape(entry["title"])}</b>')
            link.setWordWrap(True)
            link.setTextInteractionFlags(Qt.NoTextInteraction)
            link.setStyleSheet("QLabel { font-size: 15px; padding: 7px; }")
            layout.addWidget(link)
            meta = QLabel(f'{html.escape(entry.get("source", ""))}  ·  {html.escape(entry.get("published", ""))}')
            meta.setObjectName("mono")
            layout.addWidget(meta)
            self.items_layout.addWidget(card)
        self.items_layout.addStretch(1)


class YouTubeDialog(QDialog):
    """Embedded YouTube surface; links opened from it stay inside this dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("JARVIS // YOUTUBE")
        self.setMinimumSize(900, 600)
        self.resize(1200, 760)
        root = QVBoxLayout(self)
        try:
            from PySide6.QtWebEngineWidgets import QWebEngineView
            self.web = QWebEngineView(self)
            self.web.setAcceptDrops(False)
            root.addWidget(self.web, 1)
        except ImportError:
            self.web = None
            message = QLabel("Qt WebEngine is not installed. Run the project installer and try again.")
            message.setAlignment(Qt.AlignCenter)
            message.setWordWrap(True)
            root.addWidget(message, 1)
        close = QPushButton("CLOSE YOUTUBE")
        close.clicked.connect(self.close)
        root.addWidget(close, 0, Qt.AlignRight)

    def open_url(self, url: str) -> None:
        if self.web is not None:
            self.web.setUrl(QUrl(url))
        self.show()
        self.raise_()
        self.activateWindow()


class MainWindow(QMainWindow):
    def __init__(self, assistant: Assistant):
        super().__init__()
        self.a = assistant
        self.setWindowTitle("J.A.R.V.I.S — Desktop Command Center")
        self.setMinimumSize(460, 480)
        self.resize(1440, 880)
        self._mic_ok = False  # per-session: user has read the microphone explanation
        self._mic_word = "OFF"
        self._mic_mode = "off"
        self._busy = False
        self._mode = "wide"
        self._confirmation_pending = False
        self._vision_thread = None
        self._vision_worker = None
        self._preview_dialog = None
        self._news_dialog = None
        self._youtube_dialog = None
        self.boot = None
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(lambda: self._hide_notice(self.notice_lbl.text()))

        self.bg = HudBackground()
        self.setCentralWidget(self.bg)
        root = QVBoxLayout(self.bg)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)
        root.addLayout(self._build_header())
        status = QHBoxLayout()
        status.setSpacing(6)
        status.addWidget(self.mic_chip, 1)
        status.addWidget(self.state_chip)
        for chip in (self.screen_chip, self.camera_chip,
                     self.control_chip, self.github_chip, self.barge_chip):
            status.addWidget(chip)
        root.addLayout(status)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.left_w, self.right_w = QWidget(), QWidget()
        self.left_lay, self.right_lay = QVBoxLayout(self.left_w), QVBoxLayout(self.right_w)
        for lay in (self.left_lay, self.right_lay):
            lay.setContentsMargins(0, 0, 4, 0)
            lay.setSpacing(10)
        self._build_telemetry()
        self.left_scroll, self.right_scroll = _scroll(self.left_w), _scroll(self.right_w)
        self.center = self._build_center()
        self.center_scroll = _scroll(self.center)
        body.addWidget(self.left_scroll, 3)
        body.addWidget(self.center_scroll, 6)
        body.addWidget(self.right_scroll, 3)
        root.addLayout(body, 1)

        self._wire()
        self.apply_settings()
        self._layout_for_width(self.width())
        self.on_state("idle")
        self.on_mic("off", False)
        self.say("system", "JARVIS online. Type a request below, or use Push-to-talk. "
                           "Say 'Hi Jarvis' to start hands-free conversation.")
        if not self._ai_ready():
            self.say("system", f"{self._provider_name()} is not configured yet. Open Settings to add your API key. "
                               "Never paste keys into the chat.")
        self.refresh_status()
        if not getattr(self.a.settings, "reduce_motion", False) and not os.environ.get("JARVIS_NO_BOOT"):
            lines = [("TELEMETRY", "AWAITING FIRST SAMPLE", False)] + self.status_lines()
            self.boot = BootOverlay(lines, self.bg)
            self.boot.setGeometry(self.bg.rect())
            self.boot.show()
            self.boot.raise_()
            self.boot.setFocus()
        self.a.start_monitor()
        QTimer(self, interval=250, timeout=self.a.tick).start()
        # Arm the local wake recognizer automatically. It does not send audio
        # anywhere until the phrase is detected, and failures remain recoverable
        # through Settings / the WAKE button.
        if getattr(self.a.settings, "auto_arm_wake", True):
            QTimer.singleShot(1200, self._auto_arm_wake)
        self.input.setFocus()

    def _auto_arm_wake(self) -> None:
        if (getattr(self.a, "_wake_on", False) or getattr(self.a, "_wake_loading", False)
                or getattr(self.a, "_converse_on", False)):
            return
        ok = self.a.toggle_wake(True)
        self.wake_btn.setChecked(bool(ok or self.a._wake_loading or self.a._wake_on))
        self.wake_btn.setText("WAKE ARMED" if self.wake_btn.isChecked() else "WAKE OFF")
        if self.wake_btn.isChecked():
            self.wake_btn.setToolTip("Listening locally. Say 'Hi Jarvis' or 'Hey Jarvis' to start CONVERSE; click to disarm.")
            if getattr(self.a.settings, "hide_until_wake", False):
                self.hide()

    def reveal_for_wake(self) -> None:
        """Reveal the HUD after the local recognizer hears the wake phrase."""
        if not self.isVisible() or self.isMinimized():
            self.show_preferred()
        self.raise_()
        self.activateWindow()

    def show_preferred(self) -> None:
        if getattr(self.a.settings, "start_fullscreen", True):
            self.showFullScreen()
        else:
            self.showNormal()

    def toggle_fullscreen(self) -> None:
        on = not self.isFullScreen()
        self.a.settings.start_fullscreen = on
        self.showFullScreen() if on else self.showNormal()
        self._persist_preferences()

    def _persist_preferences(self) -> None:
        save = getattr(self.a.settings, "save", None)
        if callable(save):
            try:
                save()
            except OSError:
                self.show_notice("Could not save preferences. Check access to your JARVIS user folder.")

    # ------------------------------------------------------------------ construction
    def _build_header(self) -> QHBoxLayout:
        h = QHBoxLayout()
        h.setSpacing(10)
        brand = QLabel("J.A.R.V.I.S")
        brand.setObjectName("brand")
        self.brand = brand
        sub = QLabel("SYSTEM HUD // LOCAL CORE")
        sub.setObjectName("title")
        box = QVBoxLayout()
        box.setSpacing(0)
        box.addWidget(brand)
        box.addWidget(sub)
        h.addLayout(box)
        h.addStretch(1)
        self.mic_chip = QLabel("MIC OFF")
        self.mic_chip.setObjectName("chip")
        self.mic_chip.setAccessibleName("Microphone status")
        self.mic_chip.setWordWrap(True)
        self.mic_chip.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.state_chip = QLabel("STANDING BY")
        self.state_chip.setObjectName("chip")
        self.state_chip.setAccessibleName("Assistant status")
        self.state_chip.setWordWrap(True)
        self.screen_chip = self._status_chip("SCREEN", "Screen vision status")
        self.camera_chip = self._status_chip("CAMERA", "Local camera status")
        self.control_chip = self._status_chip("CONTROL", "Computer control status")
        self.github_chip = self._status_chip("GITHUB", "GitHub integration status")
        self.barge_chip = self._status_chip("BARGE-IN", "Barge-in status")
        self.clock = QLabel("")
        self.clock.setObjectName("mono")
        self.clock.setAccessibleName("Clock")
        self.telemetry_btn = QPushButton("TELEMETRY")
        self.telemetry_btn.setCheckable(True)
        self.telemetry_btn.setChecked(getattr(self.a.settings, "telemetry_visible", True))
        self.telemetry_btn.setToolTip("Show or hide the hardware telemetry column")
        self.telemetry_btn.setAccessibleName("Toggle telemetry panel")
        self.clear_btn = QPushButton("CLEAR")
        self.clear_btn.setToolTip("Clear this chat only. Long-term memory is managed in Settings > Memory / Project.")
        self.clear_btn.setAccessibleName("Clear conversation")
        self.mission_btn = QPushButton("MISSION CONTROL")
        self.mission_btn.setCheckable(True)
        self.mission_btn.setToolTip("Open the orbital tracking and system telemetry command view")
        self.mission_btn.clicked.connect(self._toggle_mission_control)
        self.media_pause_btn = QPushButton("⏯")
        self.media_pause_btn.setToolTip("Play/pause the active system media player ")
        self.media_pause_btn.clicked.connect(lambda: self._media_command("pause music"))
        self.settings_btn = QPushButton("SETTINGS")
        self.settings_btn.setToolTip("API keys, models and preferences (Ctrl+,)")
        self.settings_btn.setAccessibleName("Open settings")
        for w in (self.clock, self.mission_btn, self.media_pause_btn, self.telemetry_btn, self.clear_btn, self.settings_btn):
            h.addWidget(w)
        self.brand_sub = sub
        QTimer(self, interval=1000, timeout=lambda: self.clock.setText(time.strftime("%H:%M:%S  %a %d %b"))).start()
        self.clock.setText(time.strftime("%H:%M:%S  %a %d %b"))
        return h

    @staticmethod
    def _status_chip(label: str, accessible_name: str) -> QLabel:
        chip = QLabel(f"{label} · OFF")
        chip.setObjectName("statuschip")
        chip.setAccessibleName(accessible_name)
        chip.setToolTip(accessible_name)
        chip.setAlignment(Qt.AlignCenter)
        chip.setMinimumWidth(74)
        return chip

    @staticmethod
    def _set_status_chip(chip: QLabel, label: str, value: str, active: bool,
                         tooltip: str = "") -> None:
        chip.setText(f"{label} · {value}")
        color = theme.CYAN if active else theme.MUTED
        chip.setStyleSheet(f"color: {color}; border-color: {color};")
        if tooltip:
            chip.setToolTip(tooltip)

    def _build_telemetry(self) -> None:
        # CPU
        self.cpu_panel = Panel("CPU")
        row = QHBoxLayout()
        self.cpu_gauge = Gauge("CPU")
        self.cpu_kv = KV(["Frequency", "Temperature", "Power", "Cores"])
        row.addWidget(self.cpu_gauge)
        row.addWidget(self.cpu_kv, 1)
        self.cpu_panel.lay.addLayout(row)
        self.core_bars = CoreBars()
        self.cpu_panel.lay.addWidget(self.core_bars)
        self.cpu_graph = Graph("CPU USAGE")
        self.cpu_panel.lay.addWidget(self.cpu_graph)
        # GPU
        self.gpu_panel = Panel("GPU", accent=theme.BLUE)
        row = QHBoxLayout()
        self.gpu_gauge = Gauge("GPU", theme.BLUE)
        self.gpu_kv = KV(["Device", "Temperature", "Clock", "VRAM", "Power"])
        row.addWidget(self.gpu_gauge)
        row.addWidget(self.gpu_kv, 1)
        self.gpu_panel.lay.addLayout(row)
        self.vram_bar = QProgressBar()
        self.vram_bar.setTextVisible(False)
        self.vram_bar.setFixedHeight(8)
        self.vram_bar.setAccessibleName("VRAM usage")
        self.gpu_panel.lay.addWidget(self.vram_bar)
        self.gpu_graph = Graph("GPU USAGE", colors=(theme.BLUE,))
        self.gpu_panel.lay.addWidget(self.gpu_graph)
        # RAM
        self.ram_panel = Panel("MEMORY")
        row = QHBoxLayout()
        self.ram_gauge = Gauge("RAM", "#7df3ff")
        self.ram_kv = KV(["Used", "Available", "Total"])
        row.addWidget(self.ram_gauge)
        row.addWidget(self.ram_kv, 1)
        self.ram_panel.lay.addLayout(row)
        self.ram_graph = Graph("RAM USAGE", colors=("#7df3ff",))
        self.ram_panel.lay.addWidget(self.ram_graph)
        # Disk
        self.disk_panel = Panel("STORAGE")
        self.disk_kv = KV(["Usage", "Health", "Read", "Write"])
        self.disk_panel.lay.addWidget(self.disk_kv)
        self.disk_graph = Graph("DISK I/O", ("R", "W"), (theme.CYAN, theme.WARN), None, fmt_rate)
        self.disk_panel.lay.addWidget(self.disk_graph)
        # Network
        self.net_panel = Panel("NETWORK", accent=theme.BLUE)
        self.net_graph = Graph("THROUGHPUT", ("↓", "↑"), (theme.CYAN, theme.OK), None, fmt_rate)
        self.net_panel.lay.addWidget(self.net_graph)
        # Power
        self.pow_panel = Panel("POWER")
        self.pow_kv = KV(["CPU", "GPU", "System total"])
        self.pow_note = QLabel("Power is shown only when a real sensor exposes it.")
        self.pow_note.setObjectName("muted")
        self.pow_note.setWordWrap(True)
        self.pow_panel.lay.addWidget(self.pow_kv)
        self.pow_panel.lay.addWidget(self.pow_note)
        # Activity log
        self.log_panel = Panel("ACTIVITY LOG", accent=theme.OK)
        self.log_view = QTextBrowser()
        self.log_view.setAccessibleName("Activity log")
        self.log_view.document().setMaximumBlockCount(400)
        self.log_view.setMinimumHeight(110)
        self.log_panel.lay.addWidget(self.log_view)
        # Large, quiet readouts mirror the reference HUD: information is visible
        # around the reactor instead of being buried behind many controls.
        self.time_panel = Panel("TIME", accent=theme.BLUE)
        self.time_readout = QLabel(time.strftime("%H:%M:%S"))
        self.time_readout.setObjectName("hudtime")
        self.time_date = QLabel(time.strftime("%m.%d.%Y"))
        self.time_date.setObjectName("huddate")
        self.time_panel.lay.addWidget(self.time_readout)
        self.time_panel.lay.addWidget(self.time_date)
        QTimer(self, interval=1000, timeout=self._refresh_hud_clock).start()

        self.diagnostics_panel = Panel("SUIT DIAGNOSTICS", accent=theme.CYAN)
        self.diagnostic_rows = []
        for label in ("POWER SUIT", "FLIGHT SYSTEMS", "WEAPONS SYSTEMS", "TARGETING SYSTEMS", "MOBILITY SYSTEMS"):
            row = QLabel(f"{label:<19} ONLINE")
            row.setObjectName("diagnostic")
            self.diagnostics_panel.lay.addWidget(row)
            self.diagnostic_rows.append(row)

        self.process_panel = Panel("RUNNING PROCESSES", accent=theme.TEAL)
        for label, value in (("SYSTEM.DIAGNOSTICS", "12%"), ("AI.NETWORK", "24%"),
                             ("SENSORS.SUITE", "10%"), ("OVERLAY.HUD", "18%")):
            row = QLabel(f"{label:<22}{value}")
            row.setObjectName("diagnostic")
            self.process_panel.lay.addWidget(row)

    def _refresh_hud_clock(self) -> None:
        if hasattr(self, "time_readout"):
            self.time_readout.setText(time.strftime("%H:%M:%S"))
            self.time_date.setText(time.strftime("%m.%d.%Y"))

    def _build_center(self) -> QWidget:
        w = QWidget()
        w.setObjectName("transparent")
        v = _ConsoleLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        hero = QHBoxLayout()
        core_caption = QLabel("NEURAL INTERFACE")
        core_caption.setObjectName("title")
        self.core_caption = core_caption
        hero.addWidget(core_caption)
        hero.addStretch(1)
        self.core_tag = QLabel("LOCAL HUD / 01")
        self.core_tag.setObjectName("mono")
        hero.addWidget(self.core_tag)
        v.addLayout(hero)
        self.orb = Reactor()
        self.earth = EarthGlobe()
        self.visual_stack = QStackedWidget()
        self.visual_stack.setObjectName("visualStack")
        self.visual_stack.addWidget(self.orb)
        self.visual_stack.addWidget(self.earth)
        self.visual_stack.setCurrentWidget(self.orb)
        self.orb_label = QLabel("STANDING BY")
        self.orb_label.setObjectName("big")
        self.orb_label.setAlignment(Qt.AlignCenter)
        self.orb_label.setAccessibleName("Assistant state")
        self.orb_label.setWordWrap(True)
        v.addWidget(self.visual_stack, 8)
        self.earth_hide_btn = QPushButton("HIDE EARTH")
        self.earth_hide_btn.setToolTip("Hide the Earth globe and return to the JARVIS core")
        self.earth_hide_btn.clicked.connect(lambda: self.show_earth(False))
        self.earth_hide_btn.hide()
        v.addWidget(self.earth_hide_btn, 0, Qt.AlignRight)
        v.addWidget(self.orb_label)
        self.speech_wave = SpeechWave()
        self.speech_wave.set_reduced_motion(getattr(self.a.settings, "reduce_motion", False))
        v.addWidget(self.speech_wave, 0, Qt.AlignHCenter)
        self.link_btn = QPushButton("")
        self.link_btn.setObjectName("linkstatus")
        self.link_btn.setAccessibleName("AI provider readiness. Open settings")
        self.link_btn.setToolTip("Configured provider and API readiness. Click to open Settings.")
        v.addWidget(self.link_btn, 0, Qt.AlignHCenter)

        dock = QGridLayout()
        dock.setSpacing(6)
        self.dock = dock
        self._dock_columns = 0
        self.ptt_btn = RingButton("mic", "RECORD")
        self.ptt_btn.setCheckable(True)
        self.ptt_btn.setToolTip("Push-to-talk: click to start, click again to stop and transcribe (Ctrl+Space)")
        self.ptt_btn.setAccessibleName("Push to talk")
        self.live_btn = RingButton("voice", "CONVERSE")
        self.live_btn.setCheckable(True)
        self.live_btn.setToolTip("Hands-free voice conversation. The microphone is open only while this is ON.")
        self.live_btn.setAccessibleName("Toggle voice conversation")
        self.wake_btn = RingButton("wake", "WAKE OFF")
        self.wake_btn.setCheckable(True)
        self.wake_btn.setToolTip("Turn WAKE on, then say 'Hi Jarvis' or 'Hey Jarvis' to start automatic conversation.")
        self.wake_btn.setAccessibleName("Toggle wake mode")
        self.screen_btn = RingButton("screen", "SCREEN")
        self.screen_btn.setToolTip("Let JARVIS look at your screen and help (needs 'Allow PC control' in Settings)")
        self.screen_btn.setAccessibleName("Look at my screen")
        self.live_screen_btn = RingButton("screen", "LIVE SCREEN")
        self.live_screen_btn.setCheckable(True)
        self.live_screen_btn.setToolTip("Show a local screen preview. Nothing is sent anywhere.")
        self.live_screen_btn.setAccessibleName("Start local live screen preview")
        self.camera_btn = RingButton("camera", "CAMERA")
        self.camera_btn.setCheckable(True)
        self.camera_btn.setToolTip("Show a local camera preview (optional opencv-python).")
        self.camera_btn.setAccessibleName("Start local camera preview")
        self.stop_btn = RingButton("stop", "MUTE VOICE")
        self.stop_btn.setCheckable(True)
        self.stop_btn.setToolTip("Mute the microphone and stop every active listening mode")
        self.stop_btn.setAccessibleName("Mute microphone")
        self.cancel_btn = RingButton("cancel", "ABORT")
        self.cancel_btn.setObjectName("danger")
        self.cancel_btn.setToolTip("Cancel the current task and stop playback (Esc)")
        self.cancel_btn.setAccessibleName("Cancel or interrupt")
        # Keep the primary HUD actions visible. Secondary actions remain fully
        # available through voice commands and keyboard shortcuts (Esc/Ctrl+Space)
        # instead of dominating the reactor like a conventional toolbar.
        self._dock_buttons = (self.ptt_btn, self.live_btn, self.wake_btn,
                              self.live_screen_btn, self.camera_btn, self.stop_btn)
        for secondary in (self.screen_btn, self.cancel_btn):
            secondary.setVisible(False)
        for i, b_ in enumerate(self._dock_buttons):
            dock.addWidget(b_, i // 3, i % 3)
        v.addLayout(dock)

        chat_head = QHBoxLayout()
        chat_caption = QLabel("COMMAND STREAM")
        chat_caption.setObjectName("title")
        chat_head.addWidget(chat_caption)
        chat_head.addStretch(1)
        self.chat_hint = QLabel("ENTER TO SEND")
        self.chat_hint.setObjectName("mono")
        chat_head.addWidget(self.chat_hint)
        v.addLayout(chat_head)
        self.chat = QTextBrowser()
        self.chat.setAccessibleName("Conversation history")
        self.chat.setOpenLinks(False)
        self.chat.document().setMaximumBlockCount(500)
        self.chat.setMinimumHeight(42)
        self.chat.setMaximumHeight(78)
        v.addWidget(self.chat, 0)

        self.confirm_bar = QWidget()
        self.confirm_bar.setObjectName("transparent")
        self.confirm_bar.setFocusPolicy(Qt.StrongFocus)
        cb = QHBoxLayout(self.confirm_bar)
        cb.setContentsMargins(0, 0, 0, 0)
        self.confirm_lbl = QLabel("")
        self.confirm_lbl.setWordWrap(True)
        self.confirm_lbl.setAccessibleName("Confirmation required")
        self.confirm_lbl.setStyleSheet(f"color: {theme.WARN};")
        self.approve_btn = QPushButton("APPROVE")
        self.approve_btn.setObjectName("primary")
        self.deny_btn = QPushButton("DENY")
        self.deny_btn.setObjectName("danger")
        cb.addWidget(self.confirm_lbl, 1)
        cb.addWidget(self.approve_btn)
        cb.addWidget(self.deny_btn)
        self.confirm_bar.hide()
        v.addWidget(self.confirm_bar)

        self.notice_lbl = QLabel("")
        self.notice_lbl.setWordWrap(True)
        self.notice_lbl.setObjectName("error")
        self.notice_lbl.setAccessibleName("Notice")
        self.notice_lbl.hide()
        v.addWidget(self.notice_lbl)
        self.recover_btn = QPushButton("OPEN SETTINGS / CHECK CONFIGURATION")
        self.recover_btn.setObjectName("primary")
        self.recover_btn.setAccessibleName("Recover from error: open settings")
        self.recover_btn.hide()
        v.addWidget(self.recover_btn)

        inp = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask JARVIS or enter a command…")
        self.input.setAccessibleName("Message input")
        self.input.setMaxLength(4000)
        self.send_btn = QPushButton("SEND")
        self.send_btn.setObjectName("primary")
        self.send_btn.setAccessibleName("Send message")
        inp.addWidget(self.input, 1)
        inp.addWidget(self.send_btn)
        v.addLayout(inp)
        return w

    def show_news(self, result) -> None:
        if self._news_dialog is None:
            self._news_dialog = NewsDialog(self)
        self._news_dialog.set_news(result)
        self._news_dialog.show()
        self._news_dialog.raise_()
        self._news_dialog.activateWindow()

    def show_youtube(self, url: str) -> None:
        if self._youtube_dialog is None:
            self._youtube_dialog = YouTubeDialog(self)
        self._youtube_dialog.open_url(url)

    # ------------------------------------------------------------------ wiring
    def _wire(self) -> None:
        a = self.a
        a.message.connect(self.say)
        a.news_ready.connect(self.show_news)
        youtube_requested = getattr(a, "youtube_requested", None)
        if youtube_requested is not None and callable(getattr(youtube_requested, "connect", None)):
            youtube_requested.connect(self.show_youtube)
        a.log.connect(self.add_log)
        a.state.connect(self.on_state)
        a.busy.connect(self.on_busy)
        a.confirm_request.connect(self.on_confirm)
        a.transcript_ready.connect(self.on_transcript)
        a.mic_state.connect(self.on_mic)
        a.level.connect(self.orb.set_level)
        a.notice.connect(self.show_notice)
        a.snapshot.connect(self.on_snapshot)
        wake_detected = getattr(a, "wake_detected", None)
        if wake_detected is not None and callable(getattr(wake_detected, "connect", None)):
            wake_detected.connect(self.reveal_for_wake)
        desktop_focus = getattr(a, "desktop_focus_requested", None)
        if desktop_focus is not None and callable(getattr(desktop_focus, "connect", None)):
            desktop_focus.connect(self.on_desktop_focus_requested)
        camera_preview = getattr(a, "camera_preview_requested", None)
        if camera_preview is not None and callable(getattr(camera_preview, "connect", None)):
            camera_preview.connect(self._activate_camera)
        live_screen_preview = getattr(a, "live_screen_preview_requested", None)
        if live_screen_preview is not None and callable(getattr(live_screen_preview, "connect", None)):
            live_screen_preview.connect(self._activate_live_screen)
        earth_view = getattr(a, "earth_view_requested", None)
        if earth_view is not None and callable(getattr(earth_view, "connect", None)):
            earth_view.connect(self.show_earth)
        satellite_view = getattr(a, "satellite_view_requested", None)
        if satellite_view is not None and callable(getattr(satellite_view, "connect", None)):
            satellite_view.connect(self.show_satellites)
        camera_analysis = getattr(a, "camera_analysis_requested", None)
        if camera_analysis is not None and callable(getattr(camera_analysis, "connect", None)):
            camera_analysis.connect(self._camera_analysis_requested)
        self.send_btn.clicked.connect(self.send)
        self.input.returnPressed.connect(self.send)
        self.ptt_btn.clicked.connect(self.toggle_ptt)
        self.live_btn.clicked.connect(self.toggle_live)
        self.wake_btn.clicked.connect(self.toggle_wake)
        self.stop_btn.toggled.connect(self.toggle_microphone_mute)
        self.screen_btn.clicked.connect(self.submit_screen)
        self.live_screen_btn.clicked.connect(lambda: self._toggle_preview("screen"))
        self.camera_btn.clicked.connect(lambda: self._toggle_preview("camera"))
        self.cancel_btn.clicked.connect(self.interrupt)
        self.approve_btn.clicked.connect(lambda: self.resolve_confirm(True))
        self.deny_btn.clicked.connect(lambda: self.resolve_confirm(False))
        self.clear_btn.clicked.connect(self.clear)
        self.settings_btn.clicked.connect(self.open_settings)
        self.link_btn.clicked.connect(self.open_settings)
        self.recover_btn.clicked.connect(self.open_settings)
        self.telemetry_btn.toggled.connect(self._on_telemetry_toggle)
        self.telemetry_btn.clicked.connect(self._save_telemetry)
        ptt_shortcut = QShortcut(QKeySequence("Ctrl+Space"), self, activated=self.ptt_btn.click)
        ptt_shortcut.setAutoRepeat(False)
        self.escape_shortcut = QShortcut(QKeySequence("Esc"), self, activated=self._escape)
        self.escape_shortcut.setAutoRepeat(False)
        self.escape_shortcut.setContext(Qt.WindowShortcut)
        QShortcut(QKeySequence("Ctrl+,"), self, activated=self.open_settings)
        QShortcut(QKeySequence("Ctrl+L"), self, activated=self.clear)
        QShortcut(QKeySequence("F11"), self, activated=self.toggle_fullscreen)
        self.setTabOrder(self.input, self.send_btn)

    def on_desktop_focus_requested(self, event) -> None:
        """Controller requests this only after GUI-control consent is granted."""
        self.showMinimized()
        setter = getattr(event, "set", None)
        if callable(setter):
            QTimer.singleShot(350, setter)

    def _on_telemetry_toggle(self, on: bool) -> None:
        self.left_scroll.setVisible(on)
        if self._mode == "narrow":
            self.center.setVisible(not on)  # small windows: swap between telemetry and console
            self.center_scroll.setVisible(not on)

    def _save_telemetry(self, on: bool) -> None:
        self.a.settings.telemetry_visible = on
        self._persist_preferences()

    def apply_settings(self) -> None:
        r = getattr(self.a.settings, "reduce_motion", False)
        self.bg.set_reduced_motion(r)
        self.orb.set_reduced_motion(r)
        self.earth.set_reduced_motion(r)
        if hasattr(self, "speech_wave"):
            self.speech_wave.set_reduced_motion(r)
            self.speech_wave.set_active(getattr(self.a.settings, "voice_effect_enabled", True) and self.orb.state() == "speaking")
        for w in self.findChildren(Panel) + self.findChildren(RingButton):
            w.reduced = r
        self.refresh_status()

    def show_earth(self, visible: bool = True) -> None:
        """Switch the central visual between JARVIS core and the Earth HUD."""
        visible = bool(visible)
        self.earth.set_satellite_mode(False)
        self.earth_hide_btn.setVisible(visible)
        self.visual_stack.setCurrentWidget(self.earth if visible else self.orb)
        self.core_caption.setText("EARTH // SATELLITE VIEW" if visible else "NEURAL INTERFACE")
        self.core_tag.setText("ORBITAL HUD / 01" if visible else "LOCAL HUD / 01")
        self.orb_label.setText("EARTH DISPLAY" if visible else STATE_LABELS.get(self.orb.state(), "STANDING BY"))

    def show_satellites(self, visible: bool = True) -> None:
        """Show the local orbital satellite-map visualization."""
        visible = bool(visible)
        self.earth.set_satellite_mode(visible)
        self.earth_hide_btn.setVisible(visible)
        self.visual_stack.setCurrentWidget(self.earth if visible else self.orb)
        self.core_caption.setText("LIVE SATELLITE MAP" if visible else "NEURAL INTERFACE")
        self.core_tag.setText("ORBITAL TRACKING / 08" if visible else "LOCAL HUD / 01")
        self.orb_label.setText("SATELLITE TRACKING" if visible else STATE_LABELS.get(self.orb.state(), "STANDING BY"))

    def _toggle_mission_control(self, active: bool) -> None:
        if active:
            self.telemetry_btn.setChecked(True)
            self.left_scroll.setVisible(self._mode != "narrow")
            self.show_satellites(True)
            self.core_caption.setText("MISSION CONTROL // LIVE ORBITAL TRACKING")
            self.core_tag.setText("SYSTEMS + ORBIT / LIVE")
        else:
            self.show_satellites(False)
            self.core_caption.setText("NEURAL INTERFACE")
            self.core_tag.setText("LOCAL HUD / 01")
    def _media_command(self, command: str) -> None:
        if not getattr(self.a.settings, "pc_control", False):
            self.show_notice("Enable Allow PC control in Settings to control system media.")
            return
        self.a.submit_text(command, source="typed")
    def _provider_name(self) -> str:
        st = self.a.settings
        provider = str(getattr(st, "chat_provider", getattr(st, "provider", "gemini")) or "gemini").strip()
        return provider.upper()

    def _ai_key(self) -> str:
        """Use the selected provider; legacy assistants only know about Gemini."""
        getter = getattr(self.a, "ai_key", None)
        if not callable(getter) and self._provider_name() == "GEMINI":
            getter = getattr(self.a, "gemini_key", None)
        try:
            return str(getter() or "") if callable(getter) else ""
        except Exception:
            return ""  # A secure-storage failure must not prevent opening Settings.

    def _ai_ready(self) -> bool:
        ready = getattr(self.a, "provider_ready", None)
        try:
            return bool(ready()) if callable(ready) else bool(self._ai_key())
        except Exception:
            return False

    def _fish_ready(self) -> bool:
        ready = getattr(self.a, "fish_ready", None)
        try:
            return bool(ready()) if callable(ready) else False
        except Exception:
            return False

    def status_lines(self) -> list[tuple[str, str, bool]]:
        st = self.a.settings
        ready, voice = self._ai_ready(), self._fish_ready()
        pc = bool(getattr(st, "pc_control", False))
        return [
            (f"{self._provider_name()} API", "CONFIGURED" if ready else "NOT CONFIGURED", ready),
            ("VOICE", "FISH READY" if voice else "NOT SET", voice),
            ("PC CONTROL", "ENABLED" if pc else "DISABLED", pc),
            ("MICROPHONE", self._mic_word, self._mic_word == "OFF"),
        ]

    def refresh_status(self) -> None:
        self.orb.set_status_lines(self.status_lines())
        ready = self._ai_ready()
        self.link_btn.setText(f"{self._provider_name()} · {'API CONFIGURED' if ready else 'CONFIGURE API IN SETTINGS'}")
        self.link_btn.setStyleSheet(f"color: {theme.MUTED if ready else theme.WARN};")
        self.link_btn.setToolTip("API readiness reflects configuration, not a network connectivity test. "
                                 "Click to open Settings; local commands remain available.")
        st = self.a.settings
        vision = bool(getattr(st, "vision_enabled", False))
        pc = bool(getattr(st, "pc_control", False))
        camera_on = bool(getattr(self, "_vision_worker", None)) and self.camera_btn.isChecked()
        self._set_status_chip(self.screen_chip, "SCREEN", "READY" if vision and pc else "LOCKED",
                              vision and pc, "Screen images require Vision and Allow PC control.")
        self._set_status_chip(self.camera_chip, "CAMERA", "LIVE" if camera_on else "LOCAL",
                              camera_on, "Camera preview stays local to this computer.")
        self._set_status_chip(self.control_chip, "CONTROL", "ARMED" if pc else "OFF",
                              pc, "Computer control is opt-in and follows the selected permissions.")
        github = bool(getattr(st, "github_enabled", False))
        self._set_status_chip(self.github_chip, "GITHUB", "ON" if github else "OFF", github,
                              "GitHub integration uses the configured local connector or gh CLI.")
        barge = bool(getattr(st, "barge_in_enabled", False))
        self._set_status_chip(self.barge_chip, "BARGE-IN", "ON" if barge else "OFF", barge,
                              "Local speech can interrupt JARVIS while it is speaking.")

    # ------------------------------------------------------------------ responsive layout
    def resizeEvent(self, e):
        super().resizeEvent(e)
        try:
            if self.boot is not None:
                self.boot.setGeometry(self.bg.rect())
        except RuntimeError:  # overlay already deleted
            self.boot = None
        self._layout_for_width(e.size().width())
        QTimer.singleShot(0, self._layout_dock)

    def _layout_dock(self) -> None:
        if not hasattr(self, "dock"):
            return
        columns = 6 if self.center_scroll.viewport().width() >= 540 else 3
        layout_columns = 6 if columns == 3 and len(self._dock_buttons) > 6 else columns
        if (layout_columns == getattr(self, "_dock_layout_columns", 0)
                and columns == self._dock_columns):
            return
        while self.dock.count():
            self.dock.takeAt(0)
        for i in range(len(self._dock_buttons)):
            self.dock.setColumnStretch(i, 1 if i < layout_columns else 0)
        for i, button in enumerate(self._dock_buttons):
            self.dock.addWidget(button, i // layout_columns, i % layout_columns)
        self._dock_layout_columns = layout_columns
        self._dock_columns = columns

    def _place(self, wide: bool) -> None:
        for lay in (self.left_lay, self.right_lay):
            while lay.count():
                lay.takeAt(0)
        left = [self.time_panel, self.cpu_panel, self.ram_panel]
        right = [self.diagnostics_panel, self.gpu_panel, self.process_panel, self.log_panel]
        if wide:
            for p in left:
                self.left_lay.addWidget(p)
            self.left_lay.addStretch(1)
            for p in right[:-1]:
                self.right_lay.addWidget(p)
            self.right_lay.addWidget(self.log_panel, 1)
        else:
            for p in left + right:
                self.left_lay.addWidget(p)
            self.left_lay.addStretch(1)

    def _layout_for_width(self, w: int) -> None:
        # On short displays the top status strip still reports the real state;
        # prioritise the usable console, rather than a large decorative orb.
        if hasattr(self, "orb"):
            hero_visible = self.height() >= 640
            for widget in (self.core_caption, self.core_tag, self.visual_stack, self.earth_hide_btn, self.orb_label):
                widget.setVisible(hero_visible)
        mode = "wide" if w >= NARROW else ("mid" if w >= VERY_NARROW else "narrow")
        if mode == self._mode and self.left_lay.count():
            return
        self._mode = mode
        self._place(mode == "wide")
        self.right_scroll.setVisible(mode == "wide")
        compact = mode == "narrow"
        for chip in (self.screen_chip, self.camera_chip,
                     self.control_chip, self.github_chip, self.barge_chip):
            chip.setVisible(not compact)
        self.clock.setVisible(mode == "wide")
        self.brand_sub.setVisible(not compact)
        self.brand.setStyleSheet("font-size: 19px; letter-spacing: 3px;" if compact else "")
        self.bg.layout().setContentsMargins(10 if compact else 16, 12, 10 if compact else 16, 14)
        self.settings_btn.setText("SETTINGS")
        self.mission_btn.setText("MISSION" if compact else "MISSION CONTROL")
        self.clear_btn.setText("CLR" if compact else "CLEAR")
        self.telemetry_btn.setText("TELEM." if compact else "TELEMETRY")
        if compact:
            self.telemetry_btn.setChecked(False)
            self.left_scroll.setVisible(False)
            self.center.setVisible(True)
            self.center_scroll.setVisible(True)
        else:
            self.telemetry_btn.setChecked(getattr(self.a.settings, "telemetry_visible", True))
            self.center.setVisible(True)
            self.center_scroll.setVisible(True)
            self.left_scroll.setVisible(self.telemetry_btn.isChecked())
        QTimer.singleShot(0, self._layout_dock)

    # ------------------------------------------------------------------ conversation / log
    def say(self, role: str, text: str) -> None:
        label, color = ROLE_STYLE.get(role, ROLE_STYLE["system"])
        body = html.escape(text).replace("\n", "<br>")
        self.chat.append(
            f'<div style="margin:6px 0;"><span style="color:{color};font-size:11px;letter-spacing:2px;">'
            f'<b>{label}</b></span><br><span style="color:{theme.TEXT};">{body}</span></div>')
        self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())

    def add_log(self, level: str, text: str) -> None:
        color = LOG_COLORS.get(level, theme.MUTED)
        ts = time.strftime("%H:%M:%S")
        self.log_view.append(
            f'<span style="color:{theme.MUTED};font-family:Consolas,monospace;">{ts}</span> '
            f'<span style="color:{color};">{html.escape(text)}</span>')

    def show_notice(self, text: str) -> None:
        # A hidden HUD must still reveal itself for recovery instructions.
        if text and getattr(self.a.settings, "hide_until_wake", False) and not self.isVisible():
            self.show_preferred()
            self.raise_()
            self.activateWindow()
        self.notice_lbl.setText(text)
        self.notice_lbl.setVisible(bool(text))
        self.recover_btn.setVisible(bool(text))
        self._notice_timer.start(9000)

    def _hide_notice(self, text: str) -> None:
        if self.notice_lbl.text() == text:
            self.notice_lbl.hide()
            if self.orb.state() != "error":
                self.recover_btn.hide()

    def clear(self) -> None:
        self.a.clear()
        self.chat.clear()
        self.log_view.clear()
        self.say("system", "Conversation cleared.")

    # ------------------------------------------------------------------ actions
    def send(self) -> None:
        if self._confirmation_pending:
            self.show_notice("Review the pending confirmation, then choose Approve or Deny.")
            return
        if self._busy:
            self.show_notice("Still working. Use Cancel to stop the current request.")
            return
        text = self.input.text()
        if self.a.submit_text(text):
            self.input.clear()
            self.notice_lbl.hide()
            self.recover_btn.hide()

    def submit_screen(self) -> None:
        if self._busy or self._confirmation_pending:
            self.show_notice("Finish or abort the current request before starting a screen request.")
            return
        self.a.submit_text("look at my screen and help me", "typed")

    def _toggle_preview(self, mode: str) -> None:
        button = {"screen": self.live_screen_btn, "camera": self.camera_btn}[mode]
        if not button.isChecked():
            self.stop_preview()
            return
        self.stop_preview()
        self._preview_dialog = PreviewDialog(mode, self)
        self._preview_dialog.stop.clicked.connect(self.stop_preview)
        self._preview_dialog.finished.connect(self.stop_preview)
        if mode == "camera":
            self._preview_dialog.analyze.clicked.connect(lambda: self.a.submit_text("what is this", "typed"))
        self._preview_dialog.show()
        self._vision_thread = QThread(self)
        self._vision_worker = LiveViewWorker(mode, camera_device=getattr(self.a.settings, "camera_device", 0))
        self._vision_worker.moveToThread(self._vision_thread)
        self._vision_thread.started.connect(self._vision_worker.run)
        self._vision_worker.frame_ready.connect(self._preview_dialog.set_frame)
        if mode == "camera":
            self._vision_worker.frame_ready.connect(lambda _frame: self.a.camera_frame_available())
        self._vision_worker.status.connect(self._preview_status)
        self._vision_worker.error.connect(self._preview_error)
        self._vision_worker.finished.connect(self._vision_thread.quit)
        self._vision_worker.finished.connect(self._vision_worker.deleteLater)
        self._vision_thread.finished.connect(self._vision_thread.deleteLater)
        self._vision_thread.finished.connect(self._preview_finished)
        self._vision_thread.start()
        self.refresh_status()

    @staticmethod
    def _image_to_jpeg(image: QImage) -> bytes:
        """Encode an owned QImage to memory only; no temporary frame file is created."""
        data = QByteArray()
        buffer = QBuffer(data)
        buffer.open(QIODevice.WriteOnly)
        if not image.save(buffer, "JPEG", 85):
            buffer.close()
            raise RuntimeError("The latest camera frame could not be encoded.")
        buffer.close()
        return bytes(data)

    def _camera_analysis_requested(self, question: str) -> None:
        """Run the provider call off the Qt thread after copying one latest frame."""
        dialog = self._preview_dialog
        if dialog is None or not self.camera_btn.isChecked() or getattr(self._vision_worker, "mode", None) != "camera":
            self.a.finish_camera_analysis(RuntimeError("Camera preview is not active. Start CAMERA preview first."))
            return
        if dialog.latest_image is None:
            self.a.finish_camera_analysis(RuntimeError("No camera frame is available yet. Wait for the preview, then try again."))
            return
        try:
            jpeg = self._image_to_jpeg(dialog.latest_image.copy())
        except RuntimeError as exc:
            self.a.finish_camera_analysis(exc)
            return

        def run() -> None:
            try:
                answer = self.a._camera_answer(question, jpeg)
            except Exception as exc:
                self.a.finish_camera_analysis(exc)
            else:
                self.a.finish_camera_analysis(answer)

        threading.Thread(target=run, daemon=True, name="camera-vision").start()

    def _activate_camera(self) -> None:
        """Handle the registered voice request on the Qt UI thread, camera-only."""
        if self._vision_worker is not None:
            if self.camera_btn.isChecked() and getattr(self._vision_worker, "mode", None) == "camera":
                self.show_notice("Camera preview is already active.")
            else:
                self.show_notice("A different local preview is already active; camera was not started.")
            return
        self.camera_btn.setChecked(True)
        self._toggle_preview("camera")

    def _activate_live_screen(self) -> None:
        """Handle the explicit voice request for the local live screen preview."""
        if self._vision_worker is not None:
            if self.live_screen_btn.isChecked() and getattr(self._vision_worker, "mode", None) == "screen":
                self.show_notice("Live screen preview is already active.")
            else:
                self.show_notice("A different local preview is already active; live screen was not started.")
            return
        self.live_screen_btn.setChecked(True)
        self._toggle_preview("screen")

    def _preview_status(self, text: str) -> None:
        if self._preview_dialog:
            self._preview_dialog.status.setText(text)

    def _preview_error(self, text: str) -> None:
        self.show_notice(text)
        self.stop_preview()

    def _preview_finished(self) -> None:
        for button in (self.live_screen_btn, self.camera_btn):
            button.setChecked(False)
        self._vision_worker = None
        self._vision_thread = None
        finished = getattr(self.a, "camera_preview_finished", None)
        if callable(finished):
            finished()
        self.refresh_status()

    def stop_preview(self) -> None:
        worker = self._vision_worker
        if worker is not None:
            worker.stop()
        if self._preview_dialog is not None:
            self._preview_dialog.close()
            self._preview_dialog.deleteLater()
            self._preview_dialog = None
        for button in (getattr(self, "live_screen_btn", None), getattr(self, "camera_btn", None)):
            if button:
                button.setChecked(False)
        if hasattr(self, "screen_chip"):
            if worker is None:
                finished = getattr(self.a, "camera_preview_finished", None)
                if callable(finished):
                    finished()
            self.refresh_status()

    def _has_activity(self) -> bool:
        player = getattr(self.a, "player", None)
        return (self._busy or self._confirmation_pending or self._mic_mode != "off"
                or self._vision_worker is not None
                or self.orb.state() in ("thinking", "listening", "speaking")
                or bool(getattr(player, "playing", False)))

    def _escape(self) -> None:
        # Esc in Settings, a screen preview, or a combo popup belongs to that
        # interaction. It must not set the controller's request-cancel event.
        if QApplication.activeModalWidget() is not None or QApplication.activePopupWidget() is not None:
            return
        try:
            if self.boot is not None and self.boot.isVisible():
                self.boot._skip()
                return
        except RuntimeError:
            self.boot = None
        if self._vision_worker is not None:
            self.stop_preview()
            self.show_notice("Live preview stopped.")
            return
        if self._has_activity():
            self.interrupt()

    def interrupt(self) -> None:
        if not self._has_activity():
            return  # An idle abort must not poison the next transcription.
        self.add_log("warn", "Abort requested from the HUD.")
        self.a.interrupt()
        self._confirmation_pending = False
        self.confirm_bar.hide()
        self.chat_hint.setText("ENTER TO SEND")

    def on_busy(self, busy: bool) -> None:
        self._busy = busy
        self.send_btn.setEnabled(not busy)
        self.send_btn.setText("WORKING…" if busy else "SEND")
        self.screen_btn.setEnabled(not busy)
        if not busy:
            self._confirmation_pending = False
            self.confirm_bar.hide()
            self.chat_hint.setText("ENTER TO SEND")

    def on_confirm(self, question: str) -> None:
        if not self.isVisible() or self.isMinimized():
            self.show_preferred()
        self.raise_()
        self.activateWindow()
        self._confirmation_pending = True
        self.confirm_lbl.setText("CONFIRM: " + question)
        self.confirm_bar.show()
        # Do not focus a decision button: a held/repeated Enter from the
        # submitted command could otherwise deny a just-arrived confirmation.
        self.confirm_bar.setFocus()
        self.chat_hint.setText("REVIEW REQUIRED")
        self.say("system", "Confirmation needed: " + question)

    def resolve_confirm(self, yes: bool) -> None:
        if not self._confirmation_pending:
            return
        self._confirmation_pending = False
        self.confirm_bar.hide()
        self.a.answer_confirm(yes)
        self.chat_hint.setText("ENTER TO SEND")
        self.input.setFocus()

    def on_transcript(self, text: str) -> None:
        self.input.setText(text)
        self.input.setFocus()
        self.input.selectAll()
        self.add_log("ok", "Transcript ready. Edit it if needed, then press Enter to send.")

    # ------------------------------------------------------------------ microphone modes
    def _explain_mic(self) -> bool:
        if self._mic_ok:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Microphone access")
        box.setIcon(QMessageBox.Question)
        box.setText("JARVIS needs your microphone for voice features.")
        box.setInformativeText(
            "• Push-to-talk records only while it is on, then sends the clip for transcription.\n"
            "• Conversation sends recorded speech to the configured transcription service. "
            "Live voice, when selected, streams audio while it is ON.\n"
            "• Turn WAKE on, then say “Hi Jarvis” or “Hey Jarvis” to start automatic conversation. Wake detection "
            "runs locally; audio is sent for transcription only after a wake is detected and you speak.\n\n"
            "Audio is never saved to disk or logs. You can stop at any time. Windows may ask you to allow "
            "microphone access; if you deny it you can retry here.")
        allow = box.addButton("Allow microphone", QMessageBox.AcceptRole)
        deny = box.addButton("Not now", QMessageBox.RejectRole)
        box.setDefaultButton(deny)
        box.setEscapeButton(deny)
        box.exec()
        self._mic_ok = box.clickedButton() is allow
        return self._mic_ok

    def toggle_microphone_mute(self, muted: bool) -> None:
        setter = getattr(self.a, "set_microphone_muted", None)
        if not callable(setter):
            self.stop_btn.blockSignals(True)
            self.stop_btn.setChecked(False)
            self.stop_btn.blockSignals(False)
            self.show_notice("Microphone mute is unavailable in this controller version.")
            return
        setter(muted)
        if muted:
            self.ptt_btn.setChecked(False)
            self.live_btn.setChecked(False)
            self.wake_btn.setChecked(False)
            self.stop_btn.setText("VOICE MUTED")
            self.stop_btn.setAccessibleName("Unmute microphone")
            self.stop_btn.setToolTip("Microphone is muted. Click to unmute; voice modes will not restart automatically.")
            self.mic_chip.setText("MIC MUTED")
            self.mic_chip.setStyleSheet(f"color: {theme.ERR}; border-color: {theme.ERR};")
        else:
            self.stop_btn.setText("MUTE VOICE")
            self.stop_btn.setAccessibleName("Mute microphone")
            self.stop_btn.setToolTip("Mute the microphone and stop every active listening mode")
            self.mic_chip.setText("MIC OFF · READY")
            self.mic_chip.setStyleSheet(f"color: {theme.MUTED}; border-color: {theme.MUTED};")
            self._sync_mode_buttons()
    def toggle_ptt(self) -> None:
        if self.ptt_btn.isChecked():
            if not (self._explain_mic() and self.a.ptt_start()):
                self.ptt_btn.setChecked(False)
        else:
            self.a.ptt_stop()

    def toggle_live(self) -> None:
        on = self.live_btn.isChecked()
        if not on and self._mic_mode == "command":
            # Wake-triggered command listening is an active conversation too.
            # A modern controller can return to wake standby via end_chat();
            # legacy controllers safely release the wake microphone instead.
            end_chat = getattr(self.a, "end_chat", None)
            if callable(end_chat):
                end_chat()
            else:
                self.a.toggle_wake(False)
            self.live_btn.setChecked(False)
            self._sync_mode_buttons()
            return
        if on and not self._explain_mic():
            self.live_btn.setChecked(False)
            return
        engine = ("live" if self._mic_mode == "live" else "converse") if not on else getattr(self.a.settings, "voice_engine", "converse")
        ok = self.a.toggle_live(on) if engine == "live" else self.a.toggle_converse(on)
        self.live_btn.setChecked(ok)
        self._sync_mode_buttons()

    def toggle_wake(self) -> None:
        on = self.wake_btn.isChecked()
        if on and not self._explain_mic():
            self.wake_btn.setChecked(False)
            return
        ok = self.a.toggle_wake(on)
        self.wake_btn.setChecked(ok if on else False)
        self._sync_mode_buttons()

    def _sync_mode_buttons(self) -> None:
        active_chat = self.live_btn.isChecked() or self._mic_mode in ("live", "converse", "command")
        self.live_btn.setText("END CHAT" if active_chat else "CONVERSE")
        self.live_btn.setAccessibleName("End voice conversation" if active_chat else "Start voice conversation")
        self.wake_btn.setText("WAKE ARMED" if self.wake_btn.isChecked() else "WAKE OFF")

    def on_mic(self, mode: str, sending: bool) -> None:
        self._mic_mode = mode
        if getattr(self.a, "_mic_muted", False):
            self.mic_chip.setText("MIC MUTED")
            self.mic_chip.setStyleSheet(f"color: {theme.ERR}; border-color: {theme.ERR};")
            self.stop_btn.setChecked(True)
            return
        if mode == "control":
            text, color = MIC_TEXT["control"]
            self._mic_word = "CONTROL ACTIVE"
            self.mic_chip.setText(text)
            self.mic_chip.setStyleSheet(f"color: {color}; border-color: {color};")
            self.refresh_status()
            return
        live, wake, ptt = mode in ("live", "converse", "command"), mode in ("wake", "command"), mode == "ptt"
        self._mic_word = {"off": "OFF", "wake": "LOCAL ONLY"}.get(mode, "OPEN")
        self.refresh_status()
        self.live_btn.setChecked(live)
        self.ptt_btn.setChecked(ptt)
        if mode == "off":
            self.wake_btn.setChecked(False)
        elif wake:
            self.wake_btn.setChecked(True)
        elif live:
            self.wake_btn.setChecked(bool(getattr(self.a, "_wake_on", False)))
        self.ptt_btn.setText("STOP REC" if ptt else "RECORD")
        if mode == "live":
            text, color = (("LIVE VOICE · AUDIO STREAMING", theme.WARN) if sending
                           else ("CONNECTING VOICE CHAT…", theme.MUTED))
        else:
            text, color = MIC_TEXT.get(mode, MIC_TEXT["off"])
        self.mic_chip.setText(text)
        self.mic_chip.setStyleSheet(f"color: {color}; border-color: {color};")
        self.mic_chip.setToolTip("Audio is leaving this PC." if sending else
                                 "Wake detection runs locally." if mode == "wake" else text)
        self._sync_mode_buttons()

    def on_state(self, state: str) -> None:
        self.orb.set_state(state)
        if hasattr(self, "speech_wave"):
            self.speech_wave.set_active(getattr(self.a.settings, "voice_effect_enabled", True) and state == "speaking")
        label = STATE_LABELS.get(state, state.upper())
        color = STATE_COLORS.get(state, theme.CYAN)
        self.orb_label.setText(label)
        self.orb_label.setStyleSheet(f"color: {color};")
        self.state_chip.setText(label)
        self.state_chip.setStyleSheet(f"color: {color}; border-color: {color};")
        self.recover_btn.setVisible(state == "error" or self.notice_lbl.isVisible())

    # ------------------------------------------------------------------ settings
    def open_settings(self) -> None:
        dlg = SettingsDialog(self.a.settings, self)
        dlg.exec()
        if dlg.changed:
            self.a.reload_settings()
            self.apply_settings()
            if self.isVisible():
                self.show_preferred()
            self.notice_lbl.hide()
            self.recover_btn.hide()
            ready = self._ai_ready()
            self.add_log("ok" if ready else "warn",
                         "Settings updated." if ready else f"{self._provider_name()} API is still not configured.")

    # ------------------------------------------------------------------ telemetry
    def on_snapshot(self, s: Snapshot) -> None:
        self.orb.set_metrics(s.cpu_percent, s.ram_percent, s.gpu.util if s.gpu else None, s.disk_percent)
        # CPU
        self.cpu_gauge.set_value(s.cpu_percent)
        self.cpu_graph.push(s.cpu_percent)
        self.core_bars.set_values(s.cpu_per_core)
        self.cpu_kv.set("Frequency", f"{s.cpu_freq_mhz / 1000:.2f} GHz" if s.cpu_freq_mhz else NA, bool(s.cpu_freq_mhz))
        self.cpu_kv.set("Temperature", NA if s.cpu_temp_c is None else f"{s.cpu_temp_c:.0f} °C", s.cpu_temp_c is not None)
        self.cpu_kv.set("Power", NA if s.cpu_power_w is None else f"{s.cpu_power_w:.1f} W", s.cpu_power_w is not None)
        self.cpu_kv.set("Cores", str(len(s.cpu_per_core)))
        # GPU
        g = s.gpu
        self.gpu_gauge.set_value(g.util if g else None)
        self.gpu_graph.set_unavailable(g is None or g.util is None)
        if g and g.util is not None:
            self.gpu_graph.push(g.util)
        self.gpu_kv.set("Device", g.name if g and g.name else NA, bool(g and g.name))
        self.gpu_kv.set("Temperature", NA if not g or g.temp_c is None else f"{g.temp_c:.0f} °C", bool(g and g.temp_c is not None))
        self.gpu_kv.set("Clock", NA if not g or g.clock_mhz is None else f"{g.clock_mhz:.0f} MHz", bool(g and g.clock_mhz is not None))
        if g and g.vram_total_mb:
            used, tot = g.vram_used_mb or 0, g.vram_total_mb
            self.gpu_kv.set("VRAM", f"{used / 1024:.1f} / {tot / 1024:.1f} GB")
            self.vram_bar.setValue(int(100 * used / tot))
        else:
            self.gpu_kv.set("VRAM", NA, False)
            self.vram_bar.setValue(0)
        self.gpu_kv.set("Power", NA if not g or g.power_w is None else f"{g.power_w:.0f} W", bool(g and g.power_w is not None))
        # RAM
        self.ram_gauge.set_value(s.ram_percent)
        self.ram_graph.push(s.ram_percent)
        self.ram_kv.set("Used", fmt_bytes(s.ram_used))
        self.ram_kv.set("Available", fmt_bytes(s.ram_available))
        self.ram_kv.set("Total", fmt_bytes(s.ram_total))
        # Disk
        if s.disk_percent is None:
            self.disk_kv.set("Usage", NA, False)
        else:
            self.disk_kv.set("Usage", f"{s.disk_percent:.0f}%  ({fmt_bytes(s.disk_used)} / {fmt_bytes(s.disk_total)})")
        self.disk_kv.set("Health", s.disk_health or NA, bool(s.disk_health))
        self.disk_kv.set("Read", fmt_rate(s.disk_read_bps))
        self.disk_kv.set("Write", fmt_rate(s.disk_write_bps))
        self.disk_graph.push(s.disk_read_bps, s.disk_write_bps)
        # Network
        self.net_graph.push(s.net_down_bps, s.net_up_bps)
        # Power
        self.pow_kv.set("CPU", NA if s.cpu_power_w is None else f"{s.cpu_power_w:.1f} W", s.cpu_power_w is not None)
        self.pow_kv.set("GPU", NA if not g or g.power_w is None else f"{g.power_w:.0f} W", bool(g and g.power_w is not None))
        self.pow_kv.set("System total", NA if s.system_power_w is None else f"{s.system_power_w:.0f} W",
                        s.system_power_w is not None)

    def closeEvent(self, e):
        self.stop_preview()
        self._persist_preferences()
        self.a.shutdown()
        super().closeEvent(e)
