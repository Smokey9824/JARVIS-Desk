"""Offscreen native HUD rendering and interaction regressions (no network/audio)."""
from __future__ import annotations

import inspect
from types import SimpleNamespace

import pytest
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from jarvis.ui import theme
from jarvis.ui.main_window import MainWindow
from jarvis.ui.widgets import BootOverlay, Reactor, STATE_COLORS


class HudAssistantStub(QObject):
    message = Signal(str, str)
    log = Signal(str, str)
    state = Signal(str)
    busy = Signal(bool)
    confirm_request = Signal(str)
    transcript_ready = Signal(str)
    mic_state = Signal(str, bool)
    level = Signal(float)
    notice = Signal(str)
    snapshot = Signal(object)
    desktop_focus_requested = Signal(object)
    news_ready = Signal(object)

    def __init__(self):
        super().__init__()
        self.settings = SimpleNamespace(provider="test-provider", reduce_motion=True,
                                        pc_control=False, voice_engine="converse")
        self.key = ""
        self.requests = []
        self.confirmations = []
        self.interrupts = 0
        self.mode_calls = []
        self.player = SimpleNamespace(playing=False)

    def ai_key(self):
        return self.key

    def provider_ready(self):
        return bool(self.key)

    def gemini_key(self):
        return "legacy-key"

    def fish_ready(self):
        return False

    def start_monitor(self):
        pass

    def tick(self):
        pass

    def shutdown(self):
        pass

    def stop_speech(self):
        pass

    def clear(self):
        pass

    def reload_settings(self):
        pass

    def submit_text(self, text, source="typed"):
        self.requests.append((text, source))
        return bool(text.strip())

    def interrupt(self):
        self.interrupts += 1

    def answer_confirm(self, yes):
        self.confirmations.append(yes)

    def ptt_start(self):
        return True

    def ptt_stop(self):
        pass

    def toggle_wake(self, on):
        self.mode_calls.append(("wake", on))
        self.mic_state.emit("wake" if on else "off", False)
        return on

    def toggle_converse(self, on):
        self.mode_calls.append(("converse", on))
        self.mic_state.emit("converse" if on else "off", False)
        return on

    def toggle_live(self, on):
        self.mode_calls.append(("live", on))
        self.mic_state.emit("live" if on else "off", False)
        return on


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setStyleSheet(theme.QSS)
    return application


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setenv("JARVIS_NO_BOOT", "1")
    assistant = HudAssistantStub()
    w = MainWindow(assistant)
    w.show()
    app.processEvents()
    yield w
    w.close()
    w.deleteLater()
    app.processEvents()


def test_selected_provider_readiness_not_legacy_key(window):
    assert window.status_lines()[0] == ("TEST-PROVIDER API", "NOT CONFIGURED", False)
    assert "CONFIGURE API" in window.link_btn.text()
    assert "TEST-PROVIDER" in window.chat.toPlainText()
    window.a.key = "configured"
    window.refresh_status()
    assert window.status_lines()[0] == ("TEST-PROVIDER API", "CONFIGURED", True)
    assert "API CONFIGURED" in window.link_btn.text()


def test_legacy_key_getter_and_missing_optional_fields(window):
    del window.a.settings.provider
    window.a.ai_key = None
    window.a.provider_ready = None
    assert window._provider_name() == "GEMINI"
    assert window._ai_ready()
    window.a.gemini_key = None
    window.a.fish_ready = None
    assert not window._ai_ready()
    assert not window._fish_ready()


def test_chat_provider_setting_takes_precedence(window):
    window.a.settings.chat_provider = "selected-provider"
    window.refresh_status()
    assert window.status_lines()[0][0] == "SELECTED-PROVIDER API"
    assert "SELECTED-PROVIDER" in window.link_btn.text()


def test_secure_storage_failure_does_not_block_recovery(window):
    def fail():
        raise RuntimeError("Storage unavailable")
    window.a.provider_ready = fail
    window.a.ai_key = fail
    window.refresh_status()
    assert not window._ai_ready()
    assert window.settings_btn.isEnabled() and window.link_btn.isEnabled()


@pytest.mark.parametrize("state", list(STATE_COLORS))
def test_reactor_deterministic_native_render(app, state):
    orb = Reactor()
    orb.resize(420, 300)
    orb.set_reduced_motion(True)
    orb.set_state(state)
    orb.set_metrics(42, 61, None, 24)
    orb.set_level(0.3)
    orb.set_status_lines([("TEST API", "CONFIGURED", True)])
    images = []
    for _ in range(2):
        image = QImage(orb.size(), QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        orb.render(image)
        images.append(image)
    assert images[0] == images[1]
    assert not images[0].isNull()
    assert orb.state() == state
    assert "test api" in orb.toolTip().lower()
    phase = orb._phase
    orb._tick()
    assert orb._phase == phase
    orb.deleteLater()


def test_reactor_contains_no_polygon_emblem():
    source = inspect.getsource(Reactor.paintEvent)
    assert "drawPolygon" not in source and "closeSubpath" not in source
    assert "lineTo" not in source


@pytest.mark.parametrize("width,height,mode", [(1500, 880, "wide"), (1000, 700, "mid"),
                                               (700, 560, "narrow"), (460, 480, "narrow")])
def test_responsive_native_window(window, app, capsys, width, height, mode):
    window.resize(width, height)
    for _ in range(3):
        app.processEvents()
    assert window.size().width() == width and window.size().height() == height
    assert window._mode == mode
    assert window.settings_btn.isVisible()
    assert window.center_scroll.isVisible()
    assert window._dock_columns in (3, 6)
    assert window.grab().width() == width
    assert window.settings_btn.geometry().right() < width
    if width == 460:
        assert window._dock_columns == 3
    assert window.input.mapTo(window, window.input.rect().bottomRight()).y() < height
    assert window.center.layout().heightForWidth(window.center.width()) > 0
    assert "Error calling Python override" not in capsys.readouterr().err


def test_wake_standby_and_active_chat_are_distinct(window):
    window.on_mic("wake", False)
    assert window.wake_btn.isChecked() and not window.live_btn.isChecked()
    assert window.live_btn.text() == "CONVERSE"
    assert "STANDBY" in window.mic_chip.text()
    for mode in ("command", "converse"):
        window.on_mic(mode, False)
        assert window.live_btn.isChecked() and window.live_btn.text() == "END CHAT"
    window.on_mic("off", False)
    assert window.live_btn.text() == "CONVERSE" and not window.wake_btn.isChecked()


def test_end_wake_command_releases_legacy_mode(window):
    window.on_mic("command", False)
    window.live_btn.click()
    assert window.a.mode_calls[-1] == ("wake", False)
    assert window.live_btn.text() == "CONVERSE"


def test_escape_is_not_auto_repeated_and_idle_abort_is_inert(window):
    assert not window.escape_shortcut.autoRepeat()
    window._escape()
    window.interrupt()
    assert window.a.interrupts == 0
    window.on_busy(True)
    window._escape()
    assert window.a.interrupts == 1


def test_escape_in_modal_does_not_cancel_request(window, app):
    window.on_busy(True)
    modal = QDialog(window)
    modal.setModal(True)
    modal.show()
    app.processEvents()
    assert QApplication.activeModalWidget() is modal
    window._escape()
    assert window.a.interrupts == 0
    modal.reject()
    modal.deleteLater()


def test_escape_skips_boot_without_setting_cancel(window, app):
    window.boot = BootOverlay([], window.bg)
    window.boot.setGeometry(window.bg.rect())
    window.boot.show()
    app.processEvents()
    window.on_busy(True)
    window._escape()
    assert window.a.interrupts == 0
    window.boot.hide()
    window.boot.deleteLater()
    window.boot = None


def test_confirmation_does_not_turn_repeated_enter_into_deny(window, app):
    window.on_busy(True)
    window.on_confirm("Send one screen image?")
    app.processEvents()
    assert window.confirm_bar.hasFocus()
    QTest.keyClick(window.confirm_bar, Qt.Key_Return)
    assert window.a.confirmations == []
    assert window._confirmation_pending
    window.resolve_confirm(True)
    window.resolve_confirm(False)  # Ignore stale/repeated button activation.
    assert window.a.confirmations == [True]


def test_screen_cannot_start_duplicate_busy_request(window):
    window.on_busy(True)
    window.submit_screen()
    assert not window.a.requests and not window.screen_btn.isEnabled()
    window.on_busy(False)
    window.submit_screen()
    assert window.a.requests == [("look at my screen and help me", "typed")]


def test_error_does_not_lock_out_settings_or_retry(window):
    window.on_state("error")
    window.on_busy(False)
    assert window.recover_btn.isVisible() and window.recover_btn.isEnabled()
    assert window.settings_btn.isEnabled() and window.send_btn.isEnabled()
    window.input.setText("retry")
    window.send()
    assert window.a.requests[-1] == ("retry", "typed")


def test_approved_desktop_focus_handoff_and_confirmation_restore(window, app):
    import threading
    import time
    ready = threading.Event()
    window.a.desktop_focus_requested.emit(ready)
    assert not ready.is_set()
    app.processEvents()
    assert window.isMinimized()
    deadline = time.monotonic() + 2
    while not ready.is_set() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert ready.is_set()
    window.on_confirm("Approve the next desktop action?")
    app.processEvents()
    assert not window.isMinimized() and window.confirm_bar.isVisible()
