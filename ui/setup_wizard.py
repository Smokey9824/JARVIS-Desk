"""First-run setup: terms, AI provider (cloud key or local Ollama), speech, microphone, Fish Audio voice.

JARVIS opens only after this wizard finishes. Keys go to Windows Credential
Manager through secrets_store; nothing secret is written to settings.json.
"""
from __future__ import annotations

import importlib.util
import threading
from dataclasses import replace

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QProgressBar, QPushButton, QRadioButton, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from .. import config, secrets_store as secrets
from ..terms import TERMS_TEXT, TERMS_VERSION

CLOUD = ["gemini", "openai", "anthropic", "groq", "xai", "openrouter", "cerebras"]
KEY_URLS = {
    "gemini": "https://aistudio.google.com/apikey",
    "openai": "https://platform.openai.com/api-keys",
    "anthropic": "https://console.anthropic.com/settings/keys",
    "groq": "https://console.groq.com/keys",
    "xai": "https://console.x.ai",
    "openrouter": "https://openrouter.ai/keys",
    "cerebras": "https://cloud.cerebras.ai",
    "fish": "https://fish.audio",
}
STT_WITH_KEY = {"gemini", "openai", "groq"}
LOCAL_BASE_URL = "http://localhost:11434/v1"


def needs_setup(settings: config.Settings) -> bool:
    return not getattr(settings, "setup_complete", False) or getattr(settings, "terms_version", "") != TERMS_VERSION


class _Bridge(QObject):
    progress = Signal(str, int)
    finished = Signal(bool, str)
    level = Signal(float)


def _title(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("big")
    return label


def _muted(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(True)
    label.setTextFormat(Qt.RichText)
    label.setOpenExternalLinks(True)
    return label


def _key_edit(name: str, saved: bool) -> QLineEdit:
    edit = QLineEdit()
    edit.setEchoMode(QLineEdit.Password)
    edit.setPlaceholderText("Saved key will be kept (paste a new one to replace it)" if saved else "Paste your API key")
    edit.setAccessibleName(name)
    return edit


class SetupWizard(QDialog):
    PAGES = ["Terms of use", "AI provider", "Local AI", "Voice input", "Microphone", "JARVIS voice", "Ready"]

    def __init__(self, settings: config.Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("JARVIS Desk Setup")
        self.setMinimumSize(780, 600)
        self._bridge = _Bridge()
        self._bridge.progress.connect(self._on_progress)
        self._bridge.finished.connect(self._on_local_done)
        self._bridge.level.connect(self._on_level)
        self._local_ready = False
        self._busy = False
        self._mic = None
        self._peak = 0.0

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 18)
        brand = QLabel("JARVIS DESK")
        brand.setObjectName("brand")
        self.step = QLabel()
        self.step.setObjectName("title")
        root.addWidget(brand)
        root.addWidget(self.step)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        root.addWidget(line)

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        for build in (self._page_terms, self._page_ai, self._page_local, self._page_stt,
                      self._page_mic, self._page_voice, self._page_done):
            page = QWidget()
            layout = QVBoxLayout(page)
            layout.setContentsMargins(0, 12, 0, 0)
            layout.setSpacing(10)
            build(layout)
            layout.addStretch(1)
            self.stack.addWidget(page)

        self.error = QLabel()
        self.error.setStyleSheet("color: #ff7b89;")
        self.error.setWordWrap(True)
        root.addWidget(self.error)
        nav = QHBoxLayout()
        self.exit_btn = QPushButton("Exit")
        self.back_btn = QPushButton("Back")
        self.next_btn = QPushButton("Next")
        self.next_btn.setDefault(True)
        self.next_btn.setObjectName("primary")
        self.exit_btn.clicked.connect(self.reject)
        self.back_btn.clicked.connect(self._back)
        self.next_btn.clicked.connect(self._next)
        nav.addWidget(self.exit_btn)
        nav.addStretch(1)
        nav.addWidget(self.back_btn)
        nav.addWidget(self.next_btn)
        root.addLayout(nav)
        self._go(0)

    # ------------------------------------------------------------------ pages
    def _page_terms(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("Welcome"))
        lay.addWidget(_muted("Before you start, please read and accept the terms of use."))
        text = QTextBrowser()
        text.setMarkdown(TERMS_TEXT)
        text.setMinimumHeight(300)
        lay.addWidget(text, 1)
        self.accept_terms = QCheckBox("I have read and accept the terms of use")
        self.accept_terms.toggled.connect(self._refresh_nav)
        lay.addWidget(self.accept_terms)

    def _page_ai(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("Choose your AI"))
        self.mode_cloud = QRadioButton("Cloud AI: use an API key (fast, works on any PC)")
        self.mode_local = QRadioButton("Local AI: runs on this PC with Ollama (free and private, needs a strong PC)")
        for choice in (self.mode_cloud, self.mode_local):
            choice.setObjectName("choice")
            choice.setCursor(Qt.PointingHandCursor)
        group = QButtonGroup(self)
        group.addButton(self.mode_cloud)
        group.addButton(self.mode_local)
        local = self.settings.chat_provider == "ollama"
        (self.mode_local if local else self.mode_cloud).setChecked(True)
        lay.addWidget(self.mode_cloud)

        self.cloud_box = QWidget()
        form = QFormLayout(self.cloud_box)
        form.setContentsMargins(26, 0, 0, 0)
        self.provider = QComboBox()
        for key in CLOUD:
            self.provider.addItem(config.CHAT_PROVIDERS[key], key)
        if self.settings.chat_provider in CLOUD:
            self.provider.setCurrentIndex(CLOUD.index(self.settings.chat_provider))
        self.chat_key = QLineEdit()
        self.chat_key.setEchoMode(QLineEdit.Password)
        self.chat_key.setAccessibleName("API key")
        self.key_link = _muted("")
        self.cloud_model = QComboBox()
        self.cloud_model.setEditable(True)
        form.addRow("Provider", self.provider)
        form.addRow("API key", self.chat_key)
        form.addRow("", self.key_link)
        form.addRow("Model", self.cloud_model)
        lay.addWidget(self.cloud_box)

        lay.addWidget(self.mode_local)
        self.local_box = QWidget()
        form = QFormLayout(self.local_box)
        form.setContentsMargins(26, 0, 0, 0)
        from ..system.ollama_setup import LOCAL_MODELS
        self.local_model = QComboBox()
        self.local_model.setEditable(True)
        for tag, desc in LOCAL_MODELS.items():
            self.local_model.addItem(desc, tag)
        current = self.settings.text_model if local else config.PROVIDER_MODEL_DEFAULTS["ollama"]
        index = self.local_model.findData(current)
        if index >= 0:
            self.local_model.setCurrentIndex(index)
        else:
            self.local_model.setEditText(current)
        form.addRow("Model", self.local_model)
        form.addRow("", _muted("JARVIS installs Ollama and downloads the model on the next page."))
        lay.addWidget(self.local_box)

        self.provider.currentIndexChanged.connect(self._provider_changed)
        self.mode_cloud.toggled.connect(self._mode_changed)
        self._provider_changed()
        self._mode_changed()

    def _page_local(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("Set up local AI"))
        self.local_status = _muted("")
        lay.addWidget(self.local_status)
        self.install_btn = QPushButton("Install Ollama and download the model")
        self.install_btn.clicked.connect(self._start_local)
        lay.addWidget(self.install_btn, 0, Qt.AlignLeft)
        self.local_bar = QProgressBar()
        self.local_bar.setRange(0, 100)
        self.local_bar.setValue(0)
        lay.addWidget(self.local_bar)
        self.local_msg = _muted("")
        lay.addWidget(self.local_msg)
        lay.addWidget(_muted("Installing Ollama accepts its MIT license. The download can take a while on a slow connection."))

    def _page_stt(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("Voice input"))
        lay.addWidget(_muted("After you say the wake word, your speech is turned into text by this service."))
        form = QFormLayout()
        self.stt = QComboBox()
        self._local_stt = importlib.util.find_spec("faster_whisper") is not None
        for key, label in config.STT_PROVIDERS.items():
            if key == "local" and not self._local_stt:
                continue
            self.stt.addItem(label + (" (free key)" if key == "groq" else ""), key)
        self.stt_key = QLineEdit()
        self.stt_key.setEchoMode(QLineEdit.Password)
        self.stt_key.setAccessibleName("Speech recognition API key")
        self.stt_note = _muted("")
        form.addRow("Service", self.stt)
        form.addRow("API key", self.stt_key)
        form.addRow("", self.stt_note)
        lay.addLayout(form)
        self.stt.currentIndexChanged.connect(self._stt_changed)

    def _page_mic(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("Microphone and wake word"))
        lay.addWidget(_muted("Pick your microphone and say something. The bar should move. "
                             "Automatic skips silent virtual microphones such as Voicemod."))
        form = QFormLayout()
        self.mic = QComboBox()
        self.mic.addItem("Automatic (recommended)", -1)
        from ..system.devices import enumerate_input_devices
        from ..audio.mic import is_virtual_input
        devices, _default = enumerate_input_devices()
        seen = set()
        for dev in devices:
            if dev.name in seen:
                continue
            seen.add(dev.name)
            self.mic.addItem(dev.name + ("  (virtual)" if is_virtual_input(dev.name) else ""), dev.index)
        index = self.mic.findData(self.settings.mic_device)
        self.mic.setCurrentIndex(max(0, index))
        self.mic.currentIndexChanged.connect(self._restart_mic_test)
        self.level = QProgressBar()
        self.level.setRange(0, 100)
        self.level.setTextVisible(False)
        self.level_note = _muted("")
        form.addRow("Microphone", self.mic)
        form.addRow("Level", self.level)
        form.addRow("", self.level_note)
        lay.addLayout(form)
        self.wake_name = QCheckBox('Wake on "Jarvis" (also Hey Jarvis, Hi Jarvis and Wake up)')
        self.wake_name.setChecked(getattr(self.settings, "wake_on_name", True))
        self.auto_wake = QCheckBox("Listen for the wake word as soon as JARVIS starts")
        self.auto_wake.setChecked(True)
        lay.addWidget(self.wake_name)
        lay.addWidget(self.auto_wake)
        lay.addWidget(_muted("The wake word is detected on this PC. Start every request with \"Jarvis\", "
                             "for example: <b>Jarvis, what time is it?</b>"))

    def _page_voice(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("JARVIS voice (Fish Audio)"))
        lay.addWidget(_muted(f'JARVIS speaks with a <a href="{KEY_URLS["fish"]}">Fish Audio</a> voice. '
                             "Create an API key and copy the ID of the voice you like (from the voice's page)."))
        form = QFormLayout()
        self.fish_key = _key_edit("Fish Audio API key", secrets.has_secret(secrets.FISH))
        self.fish_voice = QLineEdit(self.settings.fish_voice_id)
        self.fish_voice.setPlaceholderText("Voice ID, for example 7f92f8afb8ec43bf81429cc1c9199cb1")
        self.fish_voice.setAccessibleName("Fish Audio voice ID")
        form.addRow("API key", self.fish_key)
        form.addRow("Voice ID", self.fish_voice)
        lay.addLayout(form)
        self.fish_skip = QCheckBox("Skip: use the built-in Windows voice for now")
        self.fish_skip.toggled.connect(lambda on: (self.fish_key.setEnabled(not on), self.fish_voice.setEnabled(not on)))
        lay.addWidget(self.fish_skip)

    def _page_done(self, lay: QVBoxLayout) -> None:
        lay.addWidget(_title("All set"))
        self.summary = _muted("")
        lay.addWidget(self.summary)
        lay.addWidget(_muted("You can change everything later in <b>Settings</b>."))

    # ------------------------------------------------------------------ AI page helpers
    def _cloud_provider(self) -> str:
        return self.provider.currentData()

    def _provider_changed(self) -> None:
        provider = self._cloud_provider()
        saved = secrets.has_secret(secrets.provider_secret_name(provider))
        self.chat_key.clear()
        self.chat_key.setPlaceholderText("Saved key will be kept (paste a new one to replace it)" if saved
                                         else f"Paste your {config.CHAT_PROVIDERS[provider]} key")
        self.key_link.setText(f'<a href="{KEY_URLS[provider]}">Get a {config.CHAT_PROVIDERS[provider]} key</a>')
        self.cloud_model.clear()
        default = config.PROVIDER_MODEL_DEFAULTS[provider]
        models = [default] + (config.TEXT_MODEL_CHOICES[1:] if provider == "gemini" else [])
        if self.settings.chat_provider == provider and self.settings.text_model not in models:
            models.insert(0, self.settings.text_model)
        self.cloud_model.addItems(models)
        if self.settings.chat_provider == provider:
            self.cloud_model.setCurrentText(self.settings.text_model)

    def _mode_changed(self) -> None:
        cloud = self.mode_cloud.isChecked()
        self.cloud_box.setEnabled(cloud)
        self.local_box.setEnabled(not cloud)

    def _local_tag(self) -> str:
        data = self.local_model.currentData()
        text = self.local_model.currentText().strip()
        return data if data and self.local_model.itemText(self.local_model.currentIndex()) == text else text

    # ------------------------------------------------------------------ local page helpers
    def _check_local(self) -> None:
        from ..system import ollama_setup as ol
        model = self._local_tag()
        installed = ol.ollama_installed()
        running = installed and ol.server_running()
        have = running and model in ol.installed_models()
        self._local_ready = have
        rows = [("Ollama installed", installed), ("Ollama running", running), (f"Model {model} downloaded", have)]
        self.local_status.setText("<br>".join(f"{'&#10003;' if ok else '&#9675;'} {name}" for name, ok in rows))
        self.install_btn.setText("Everything is ready" if have else
                                 ("Download the model" if installed else "Install Ollama and download the model"))
        self.install_btn.setEnabled(not have and not self._busy)
        if have:
            self.local_bar.setValue(100)
        self._refresh_nav()

    def _start_local(self) -> None:
        from ..system import ollama_setup as ol
        self._busy = True
        self.error.clear()
        self.install_btn.setEnabled(False)
        self._refresh_nav()
        model = self._local_tag()

        def work():
            try:
                ol.setup_local(model, self._bridge.progress.emit)
                self._bridge.finished.emit(True, "")
            except Exception as exc:  # user-safe messages from ollama_setup
                self._bridge.finished.emit(False, str(exc) or "Local setup failed.")

        threading.Thread(target=work, daemon=True, name="setup-ollama").start()

    def _on_progress(self, message: str, percent: int) -> None:
        self.local_msg.setText(message)
        if percent < 0:
            self.local_bar.setRange(0, 0)
        else:
            self.local_bar.setRange(0, 100)
            self.local_bar.setValue(percent)

    def _on_local_done(self, ok: bool, message: str) -> None:
        self._busy = False
        self.local_bar.setRange(0, 100)
        if not ok:
            self.error.setText(message)
        self._check_local()

    # ------------------------------------------------------------------ speech page helpers
    def _prepare_stt(self) -> None:
        provider = None if self.mode_local.isChecked() else self._cloud_provider()
        current = self.settings.stt_provider
        # Local AI: Groq Whisper is free and fast, and Gemini's free tier hits its rate limit quickly,
        # so never fall back to Gemini just because it happened to be the old setting or default.
        if provider in STT_WITH_KEY:
            pick = provider
        elif provider is None and self._stt_key_known("groq"):
            pick = "groq"
        elif current in STT_WITH_KEY and current != "gemini" and self._stt_key_known(current):
            pick = current
        elif self._local_stt and provider is None:
            pick = "local"
        else:
            pick = "groq"
        self.stt.setCurrentIndex(max(0, self.stt.findData(pick)))
        self._stt_changed()

    def _stt_key_known(self, provider: str) -> bool:
        if self.mode_cloud.isChecked() and provider == self._cloud_provider() and self.chat_key.text().strip():
            return True
        return (secrets.has_secret(secrets.stt_secret_name(provider))
                or secrets.has_secret(secrets.provider_secret_name(provider)))

    def _stt_changed(self) -> None:
        provider = self.stt.currentData()
        if provider not in STT_WITH_KEY:
            self.stt_key.setEnabled(False)
            self.stt_key.setPlaceholderText("No key needed")
            self.stt_note.setText("Runs on this PC.")
            return
        self.stt_key.setEnabled(True)
        self.stt_key.clear()
        same = self.mode_cloud.isChecked() and provider == self._cloud_provider()
        if same:
            self.stt_key.setPlaceholderText("Uses the same key as your AI provider")
        elif self._stt_key_known(provider):
            self.stt_key.setPlaceholderText("Saved key will be kept (paste a new one to replace it)")
        else:
            self.stt_key.setPlaceholderText(f"Paste your {config.CHAT_PROVIDERS[provider]} key")
        tip = " Groq gives free keys and is very fast." if provider == "groq" else ""
        self.stt_note.setText(f'<a href="{KEY_URLS[provider]}">Get a key</a>.{tip}')

    # ------------------------------------------------------------------ mic page helpers
    def _start_mic_test(self) -> None:
        from ..audio.mic import MicError, MicStream, rms_level
        self._stop_mic_test()
        self._peak = 0.0
        self._mic = MicStream(lambda chunk: self._bridge.level.emit(rms_level(chunk)), device=int(self.mic.currentData()))
        try:
            self._mic.start()
            self.level_note.setText("Listening... say \"Jarvis\".")
        except MicError as exc:
            self._mic = None
            self.level_note.setText(str(exc))

    def _stop_mic_test(self) -> None:
        mic, self._mic = self._mic, None
        if mic:
            mic.stop()

    def _restart_mic_test(self) -> None:
        if self.stack.currentIndex() == 4:
            self._start_mic_test()

    def _on_level(self, value: float) -> None:
        self.level.setValue(int(min(1.0, value) * 100))
        self._peak = max(self._peak, value)
        if self._peak >= 0.05:
            self.level_note.setText("Your microphone works.")

    # ------------------------------------------------------------------ navigation
    def _visible(self, index: int) -> bool:
        return not (index == 2 and self.mode_cloud.isChecked())

    def _go(self, index: int) -> None:
        if self.stack.currentIndex() == 4 and index != 4:
            self._stop_mic_test()
        self.stack.setCurrentIndex(index)
        shown = [i for i in range(len(self.PAGES)) if self._visible(i)]
        self.step.setText(f"STEP {shown.index(index) + 1} OF {len(shown)}  ·  {self.PAGES[index].upper()}")
        self.error.clear()
        if index == 2:
            self._check_local()
        elif index == 3:
            self._prepare_stt()
        elif index == 4:
            QTimer.singleShot(100, self._start_mic_test)
        elif index == 6:
            self.summary.setText(self._summary())
        self._refresh_nav()

    def _refresh_nav(self) -> None:
        index = self.stack.currentIndex()
        self.back_btn.setEnabled(index > 0 and not self._busy)
        self.next_btn.setText("Launch JARVIS" if index == len(self.PAGES) - 1 else "Next")
        ok = True
        if index == 0:
            ok = self.accept_terms.isChecked()
        elif index == 2:
            ok = self._local_ready and not self._busy
        self.next_btn.setEnabled(ok)

    def _back(self) -> None:
        index = self.stack.currentIndex() - 1
        while index > 0 and not self._visible(index):
            index -= 1
        self._go(max(0, index))

    def _next(self) -> None:
        index = self.stack.currentIndex()
        problem = self._validate(index)
        if problem:
            self.error.setText(problem)
            return
        if index == len(self.PAGES) - 1:
            self._finish()
            return
        index += 1
        while not self._visible(index):
            index += 1
        self._go(index)

    def _validate(self, index: int) -> str:
        if index == 1 and self.mode_cloud.isChecked():
            provider = self._cloud_provider()
            if not self.chat_key.text().strip() and not secrets.has_secret(secrets.provider_secret_name(provider)):
                return f"Paste your {config.CHAT_PROVIDERS[provider]} API key, or choose Local AI."
            if not self.cloud_model.currentText().strip():
                return "Choose a model."
        if index == 1 and self.mode_local.isChecked() and not self._local_tag():
            return "Choose a local model."
        if index == 3:
            provider = self.stt.currentData()
            if provider in STT_WITH_KEY and not self.stt_key.text().strip() and not self._stt_key_known(provider):
                return "Paste a key for voice input, or pick a service you already have a key for."
        if index == 5 and not self.fish_skip.isChecked():
            if not self.fish_key.text().strip() and not secrets.has_secret(secrets.FISH):
                return "Paste your Fish Audio API key, or tick Skip."
            if not self.fish_voice.text().strip():
                return "Paste the Fish Audio voice ID, or tick Skip."
        return ""

    def _summary(self) -> str:
        if self.mode_cloud.isChecked():
            ai = f"{config.CHAT_PROVIDERS[self._cloud_provider()]}, model {self.cloud_model.currentText().strip()}"
        else:
            ai = f"Local Ollama, model {self._local_tag()}"
        voice = "Built-in Windows voice" if self.fish_skip.isChecked() else "Fish Audio"
        return (f"<b>AI:</b> {ai}<br><b>Voice input:</b> {self.stt.currentText()}<br>"
                f"<b>Microphone:</b> {self.mic.currentText()}<br><b>JARVIS voice:</b> {voice}<br><br>"
                "Say <b>\"Jarvis\"</b> to wake it, then talk. Start every request with \"Jarvis\".")

    def _finish(self) -> None:
        try:
            if self.mode_cloud.isChecked():
                provider = self._cloud_provider()
                if self.chat_key.text().strip():
                    secrets.set_secret(secrets.provider_secret_name(provider), self.chat_key.text().strip())
                chat = dict(chat_provider=provider, api_base_url="", text_model=self.cloud_model.currentText().strip())
            else:
                chat = dict(chat_provider="ollama", api_base_url=LOCAL_BASE_URL, text_model=self._local_tag())
            stt = self.stt.currentData()
            if stt in STT_WITH_KEY and self.stt_key.text().strip():
                secrets.set_secret(secrets.stt_secret_name(stt), self.stt_key.text().strip())
            if not self.fish_skip.isChecked() and self.fish_key.text().strip():
                secrets.set_secret(secrets.FISH, self.fish_key.text().strip())
        except secrets.SecretStoreError as exc:
            self.error.setText(f"Could not save a key in Windows Credential Manager: {exc}")
            return
        engine = self.settings.voice_engine if chat["chat_provider"] == "gemini" else "converse"
        self.settings = replace(
            self.settings, **chat,
            stt_provider=stt, stt_model=config.STT_MODEL_DEFAULTS[stt],
            fish_voice_id="" if self.fish_skip.isChecked() else self.fish_voice.text().strip(),
            voice_engine=engine, mic_device=int(self.mic.currentData()),
            wake_on_name=self.wake_name.isChecked(), auto_arm_wake=self.auto_wake.isChecked(),
            setup_complete=True, terms_version=TERMS_VERSION,
            mic_allowed=True,       # the user chose and tested the microphone here; don't ask again
        )
        self.settings.save()
        self.accept()

    def done(self, result: int) -> None:  # noqa: D401 - Qt override
        self._stop_mic_test()
        super().done(result)


def run_setup_if_needed(settings: config.Settings | None = None) -> bool:
    """Show the wizard on first launch. Returns False if the user exits without finishing."""
    settings = settings or config.Settings.load()
    if not needs_setup(settings):
        return True
    wizard = SetupWizard(settings)
    return wizard.exec() == QDialog.Accepted
