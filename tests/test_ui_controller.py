import pytest
from PySide6.QtWidgets import QApplication

from jarvis import secrets_store as secrets
from jarvis.controller import Assistant, MISSING_KEY_MSG
from jarvis.ui import theme
from jarvis.ui.main_window import MainWindow
from jarvis.ui.settings_dialog import SettingsDialog


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    a.setStyleSheet(theme.QSS)
    return a


@pytest.fixture
def win(app, monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.delenv("JARVIS_GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(secrets, "get_secret", lambda n: "")
    asst = Assistant()
    w = MainWindow(asst)
    w.show()
    yield w
    asst.shutdown()


def test_mic_never_opened_at_startup(win):
    assert not win.a.hub.active and win.a.hub.consumers() == []
    assert not win.live_btn.isChecked() and not win.wake_btn.isChecked() and not win.ptt_btn.isChecked()
    assert win.mic_chip.text() == "MIC OFF"


def test_hide_until_wake_hides_and_reveals_hud(win, monkeypatch, app):
    win.a.settings.hide_until_wake = True
    monkeypatch.setattr(win.a, "toggle_wake", lambda on: True)
    win._auto_arm_wake()
    app.processEvents()
    assert win.wake_btn.isChecked() and not win.isVisible()
    win.reveal_for_wake()
    app.processEvents()
    assert win.isVisible()


def test_missing_key_shows_settings_instruction(win, app):
    win.input.setText("hello")
    win.send()
    _wait_idle(win, app)
    assert "Settings" in win.chat.toPlainText()
    assert win.a._busy is False and win.send_btn.isEnabled()


def test_key_pasted_in_chat_is_blocked(win, monkeypatch):
    monkeypatch.setattr(secrets, "get_secret", lambda n: "K")
    sent = []
    monkeypatch.setattr(win.a, "_request", lambda *a: sent.append(a))
    assert win.a.submit_text("my key is AIza" + "x" * 35) is False and not sent
    assert "API key" in win.notice_lbl.text()


def test_live_and_wake_refuse_without_key(win):
    assert win.a.toggle_live(True) is False and not win.a._live_on
    assert win.a.toggle_wake(True) is False and not win.a._wake_on
    assert win.a.ptt_start() is False
    assert not win.a.hub.active


def test_duplicate_send_ignored_while_busy(win, monkeypatch):
    monkeypatch.setattr(secrets, "get_secret", lambda n: "K")
    import threading
    gate = threading.Event()
    monkeypatch.setattr(win.a, "_request", lambda *a: gate.wait(2))
    assert win.a.submit_text("one") is True
    assert win.a.submit_text("two") is False
    gate.set()
    win.a._finish_request()


def test_confirmation_deny_and_cancel(win):
    import threading
    win.a.settings.auto_approve_sensitive = False
    out = []
    t = threading.Thread(target=lambda: out.append(win.a._ask_confirm("Delete stuff?")))
    t.start()
    import time; time.sleep(0.3)
    win.a.answer_confirm(False)
    t.join(2)
    assert out == [False]
    t = threading.Thread(target=lambda: out.append(win.a._ask_confirm("Again?")))
    t.start(); time.sleep(0.3)
    win.a.cancel(); t.join(2)
    assert out[-1] is False


def test_responsive_modes(win, app):
    for w, mode in ((1500, "wide"), (1000, "mid"), (700, "narrow")):
        win.resize(w, 700)
        app.processEvents()
        assert win._mode == mode


def test_settings_dialog_save_error_not_claimed(app, monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from jarvis import config
    d = SettingsDialog(config.Settings())

    def boom(*a):
        raise secrets.SecretStoreError("Windows secure storage refused to save the key.")
    monkeypatch.setattr(secrets, "set_secret", boom)
    d.gem_key.setText("AIzaSomething")
    d.save()
    assert "NOT saved" in d.status.text() and not d.changed


def test_settings_validates_model_ids(app, monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from jarvis import config
    d = SettingsDialog(config.Settings())
    d.text_model.setCurrentText("bad model; rm -rf")
    d.save()
    assert not d.changed and "Model IDs" in d.status.text()


def _wait_idle(win, app, secs=5):
    import time
    end = time.time() + secs
    while time.time() < end and not win.a._idle.is_set():
        app.processEvents(); time.sleep(0.02)
    app.processEvents()
    assert win.a._idle.is_set()


def test_end_to_end_action_and_error_paths(win, app, monkeypatch):
    from jarvis.providers import errors, gemini_text
    monkeypatch.setattr(secrets, "get_secret", lambda n: "K")
    opened = []
    win.a.ctx.open_url = lambda u: opened.append(u) or True
    monkeypatch.setattr(gemini_text, "generate",
                        lambda *a, **k: '{"reply":"","steps":[{"action":"open_website","args":{"site":"youtube"}}]}')
    assert win.a.submit_text("open youtube")
    _wait_idle(win, app)
    assert opened == ["https://www.youtube.com"]
    assert "OK: Opened YouTube." in win.chat.toPlainText()
    assert win.send_btn.isEnabled()

    def fail(*a, **k):
        raise errors.Overloaded("Gemini is temporarily overloaded (503).")
    monkeypatch.setattr(gemini_text, "generate", fail)
    assert win.a.submit_text("hello again")
    _wait_idle(win, app)
    assert "overloaded (503)" in win.chat.toPlainText()
    assert win.send_btn.isEnabled() and win.send_btn.text() == "SEND"


def test_chat_reply_uses_selected_provider(win, app, monkeypatch):
    from jarvis.providers import gemini_text
    monkeypatch.setattr(secrets, "get_secret", lambda n: "K")
    monkeypatch.setattr(gemini_text, "generate", lambda *a, **k: '{"reply":"Hello there.","steps":[]}')
    win.a.submit_text("hi")
    _wait_idle(win, app)
    assert "Hello there." in win.chat.toPlainText()
    assert win.a.settings.chat_provider == "gemini"
    # Multi-provider is now an explicit user requirement. Gemini selection
    # must still use Gemini, rather than silently failing over elsewhere.


def test_spoken_yes_no_parsing():
    assert Assistant.is_yes("Yes, go ahead.") and Assistant.is_yes("sure") and Assistant.is_yes("OK")
    assert not Assistant.is_yes("no") and not Assistant.is_yes("don't do it") and not Assistant.is_yes("")
    assert not Assistant.is_yes("yes... actually cancel")


def test_preview_dialog_camera_analysis_button_wiring(app):
    from jarvis.ui.main_window import PreviewDialog
    camera = PreviewDialog("camera")
    screen = PreviewDialog("screen")
    assert not camera.analyze.isHidden() and camera.analyze.accessibleName() == "Analyze latest camera frame"
    assert screen.analyze.isHidden()
