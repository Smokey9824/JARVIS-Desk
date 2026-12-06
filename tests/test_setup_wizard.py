"""First-run setup wizard: gating, validation and what it saves (keys go to the secret store only)."""
import json

import pytest

from jarvis import config
from jarvis.terms import TERMS_VERSION


@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    saved = {}
    from jarvis import secrets_store
    monkeypatch.setattr(secrets_store, "set_secret", lambda name, value: saved.__setitem__(name, value))
    monkeypatch.setattr(secrets_store, "has_secret", lambda name: name in saved)
    from jarvis.ui import setup_wizard
    monkeypatch.setattr(setup_wizard.SetupWizard, "_start_mic_test", lambda self: None)
    return saved, tmp_path


def test_needs_setup_until_terms_accepted():
    from jarvis.ui.setup_wizard import needs_setup
    assert needs_setup(config.Settings())
    assert not needs_setup(config.Settings(setup_complete=True, terms_version=TERMS_VERSION))
    assert needs_setup(config.Settings(setup_complete=True, terms_version="0"))


def test_cloud_setup_saves_keys_in_store_not_settings(qapp, store):
    saved, tmp = store
    from jarvis.ui.setup_wizard import SetupWizard
    w = SetupWizard(config.Settings())
    assert not w.next_btn.isEnabled()          # terms must be accepted first
    w.accept_terms.setChecked(True)
    w._next()
    w.mode_cloud.setChecked(True)
    w.provider.setCurrentIndex(w.provider.findData("groq"))
    w._next()
    assert "API key" in w.error.text()          # a key is required
    w.chat_key.setText("gsk-test-chat")
    w._next()
    assert w.stack.currentIndex() == 3          # local AI page skipped for cloud
    assert w.stt.currentData() == "groq"        # same provider, same key
    w._next()
    w._next()                                   # microphone page
    w.fish_key.setText("fish-test")
    w.fish_voice.setText("voice123")
    w._next()
    w._next()                                   # Launch JARVIS
    assert w.result() == SetupWizard.Accepted
    assert saved == {"groq_api_key": "gsk-test-chat", "fish_api_key": "fish-test"}
    text = (tmp / "JARVIS" / "settings.json").read_text(encoding="utf-8")
    data = json.loads(text)
    assert data["chat_provider"] == "groq" and data["setup_complete"] and data["terms_version"] == TERMS_VERSION
    assert data["fish_voice_id"] == "voice123" and data["voice_engine"] == "converse"
    assert "gsk-test-chat" not in text and "fish-test" not in text


def test_local_setup_blocks_until_model_ready(qapp, store, monkeypatch):
    from jarvis.system import ollama_setup
    from jarvis.ui.setup_wizard import SetupWizard
    ready = {"model": False}
    monkeypatch.setattr(ollama_setup, "ollama_installed", lambda: True)
    monkeypatch.setattr(ollama_setup, "server_running", lambda: True)
    monkeypatch.setattr(ollama_setup, "installed_models", lambda: {"gemma4:12b"} if ready["model"] else set())
    w = SetupWizard(config.Settings())
    w.accept_terms.setChecked(True)
    w._next()
    w.mode_local.setChecked(True)
    w._next()
    assert w.stack.currentIndex() == 2 and not w.next_btn.isEnabled()
    ready["model"] = True
    w._check_local()
    assert w.next_btn.isEnabled()
    w._next()
    assert w.stack.currentIndex() == 3


def test_fish_can_be_skipped(qapp, store):
    from jarvis.ui.setup_wizard import SetupWizard
    w = SetupWizard(config.Settings())
    w.fish_skip.setChecked(True)
    assert w._validate(5) == ""
    w.fish_skip.setChecked(False)
    assert "Fish Audio" in w._validate(5)


def test_microphone_permission_is_asked_once_and_remembered(qapp, monkeypatch, tmp_path):
    from types import SimpleNamespace
    from PySide6.QtWidgets import QMessageBox
    from jarvis.ui import main_window
    monkeypatch.setenv("APPDATA", str(tmp_path))
    asked = []

    class Box:
        AcceptRole, RejectRole, Question = QMessageBox.AcceptRole, QMessageBox.RejectRole, QMessageBox.Question
        def __init__(self, *_): self.buttons = []
        def __getattr__(self, _name): return lambda *a, **k: None
        def addButton(self, text, role): self.buttons.append(text); return text
        def exec(self): asked.append(1)
        def clickedButton(self): return self.buttons[0]   # the "Allow microphone" button

    monkeypatch.setattr(main_window, "QMessageBox", Box)
    assert config.Settings().mic_allowed               # allowed by default: no dialog at all
    win = SimpleNamespace(a=SimpleNamespace(settings=config.Settings(mic_allowed=False)), _mic_ok=False)
    assert main_window.MainWindow._explain_mic(win) and len(asked) == 1
    assert config.Settings.load().mic_allowed            # saved for next launch
    assert main_window.MainWindow._explain_mic(win) and len(asked) == 1   # not asked again
    win.a.settings = config.Settings.load()
    win.a.settings.mic_allowed = False                    # taken back in Settings
    win._mic_ok = False
    main_window.MainWindow._explain_mic(win)
    assert len(asked) == 2


def test_wizard_counts_as_microphone_permission(qapp, store):
    saved, tmp = store
    from jarvis.ui.setup_wizard import SetupWizard
    w = SetupWizard(config.Settings())
    w.mode_local.setChecked(True)
    w.fish_skip.setChecked(True)
    w._finish()
    assert config.Settings.load().mic_allowed
