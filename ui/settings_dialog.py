"""Settings screen. All API/email secrets go only to the OS keyring."""
from __future__ import annotations

import os
import re
import threading
from dataclasses import replace

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QLabel, QLineEdit, QPushButton, QSpinBox,
                               QScrollArea, QTabWidget, QListWidget, QListWidgetItem, QHBoxLayout, QVBoxLayout, QWidget, QMessageBox)

from .. import config
from .. import secrets_store as secrets
from ..providers import errors
from ..providers import ollama
from ..providers.router import ProviderRouter
from ..providers.compatible import validate_base_url
from ..system import devices

# Provider/model namespaces and Ollama tags are valid, not shell commands.
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:\-]{0,199}$")


def _key_field(placeholder: str, name: str) -> QLineEdit:
    field = QLineEdit()
    field.setEchoMode(QLineEdit.Password)
    field.setPlaceholderText(placeholder)
    field.setAccessibleName(name)
    field.setClearButtonEnabled(True)
    return field


def _models(items: list[str], current: str, name: str) -> QComboBox:
    field = QComboBox()
    field.setEditable(True)
    field.addItems(items)
    field.setCurrentText(current)
    field.setAccessibleName(name)
    return field


def _select(items: dict[str, str], current: str, name: str) -> QComboBox:
    field = QComboBox()
    for value, label in items.items():
        field.addItem(label, value)
    field.setCurrentIndex(max(0, field.findData(current)))
    field.setAccessibleName(name)
    return field


class SettingsDialog(QDialog):
    test_done = Signal(str, bool)
    ollama_done = Signal(list, str)

    def __init__(self, settings: config.Settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle("JARVIS — Settings")
        self.setMinimumWidth(660)
        self.resize(860, 650)
        self.settings = settings
        self.changed = False
        self._chat_models = {settings.chat_provider: settings.text_model}
        self._chat_endpoints = {settings.chat_provider: settings.api_base_url}
        self._stt_models = {settings.stt_provider: settings.stt_model}
        self._last_chat = settings.chat_provider
        self._last_stt = settings.stt_provider

        lay = QVBoxLayout(self)
        head = QLabel("ASSISTANT SETTINGS")
        head.setObjectName("title")
        lay.addWidget(head)
        info = QLabel("Keys and passwords stay in Windows Credential Manager, never in the settings file. "
                      "Requests go only to the provider selected for chat or speech. A custom endpoint receives "
                      "your custom key and prompts; use a company you trust.")
        info.setWordWrap(True)
        info.setObjectName("muted")
        lay.addWidget(info)
        tabs = QTabWidget()
        tabs.tabBar().hide()
        shell = QHBoxLayout()
        sidebar = QWidget()
        sidebar.setObjectName("settingsSidebar")
        sidebar.setFixedWidth(205)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(9, 9, 9, 9)
        side_title = QLabel("SETTINGS")
        side_title.setObjectName("title")
        side.addWidget(side_title)
        self.settings_search = QLineEdit()
        self.settings_search.setPlaceholderText("Search settings")
        self.settings_search.setAccessibleName("Search settings pages")
        side.addWidget(self.settings_search)
        self.settings_nav = QListWidget()
        self.settings_nav.setAccessibleName("Settings categories")
        self.settings_nav.setStyleSheet("QListWidget { background: rgba(5,15,24,245); border: 0; } QListWidget::item { padding: 10px 8px; border-radius: 4px; } QListWidget::item:selected { background: rgba(20,78,101,210); color: #62efff; } QListWidget::item:hover { background: rgba(14,46,62,190); }")
        sidebar.setStyleSheet("QWidget#settingsSidebar { background: rgba(8,22,32,225); border: 1px solid #1d4054; border-radius: 8px; }")
        side.addWidget(self.settings_nav, 1)
        nav_aliases = {"Assistant / Mic": "General", "Chat / Vision": "AI Providers", "Speech": "Voice & Audio", "Memory / Project": "Memory & Workspace", "Daily Briefing": "Automation & Presence", "Email (optional)": "Email", "Connected Apps": "Connected Apps"}
        shell.addWidget(sidebar)
        shell.addWidget(tabs, 1)
        lay.addLayout(shell, 1)

        def tab(title):
            page = QWidget()
            layout = QVBoxLayout(page)
            form = QFormLayout()
            form.setLabelAlignment(Qt.AlignRight)
            layout.addLayout(form)
            layout.addStretch(1)
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QScrollArea.NoFrame)
            scroll.setWidget(page)
            tabs.addTab(scroll, title)
            self.settings_nav.addItem(QListWidgetItem(nav_aliases.get(title, title)))
            return layout, form

        chat_lay, chat = tab("Chat / Vision")
        self.provider = _select(config.CHAT_PROVIDERS, settings.chat_provider, "Chat provider")
        self.chat_provider = self.provider
        chat.addRow("Chat provider", self.provider)
        self.endpoint = QLineEdit()
        self.api_base_url = self.endpoint
        self.endpoint.setAccessibleName("API base URL")
        self.endpoint.setPlaceholderText("https://your-company.example/v1 (base URL, not /chat/completions)")
        chat.addRow("API base URL", self.endpoint)
        self.text_model = _models(config.TEXT_MODEL_CHOICES, settings.text_model, "Chat model ID")
        chat.addRow("Model ID (editable)", self.text_model)
        self.ollama_refresh = QPushButton("Detect local Ollama models")
        self.ollama_refresh.setAccessibleName("Refresh Ollama models")
        self.ollama_refresh.setToolTip("Ask only the configured localhost Ollama endpoint for installed model IDs.")
        self.ollama_refresh.clicked.connect(self.refresh_ollama_models)
        chat.addRow("Ollama models", self.ollama_refresh)
        self.chat_key = _key_field("", "Selected chat provider API key")
        self.gem_key = self.chat_key  # legacy tests and Gemini-default integrations
        chat.addRow("Chat API key", self.chat_key)
        self.vision = QCheckBox("Allow screenshots / images (the selected model must support vision)")
        self.vision.setChecked(settings.vision_enabled)
        chat.addRow("Vision capability", self.vision)
        hint = QLabel("Use a model ID from the provider's own catalog. Slashes and colons are supported. "
                      "ChatGPT/Grok subscriptions do not necessarily include API credits. "
                      "Ollama needs a running server and an installed model, but no API key. "
                      "Anthropic JSON is prompt-based and validated, not schema-enforced.")
        hint.setWordWrap(True)
        chat_lay.insertWidget(1, hint)

        speech_lay, speech = tab("Speech")
        self.stt_provider = _select(config.STT_PROVIDERS, settings.stt_provider, "Speech recognition provider")
        speech.addRow("Speech-to-text provider", self.stt_provider)
        self.stt_model = _models([settings.stt_model], settings.stt_model, "Speech recognition model")
        speech.addRow("STT model (editable)", self.stt_model)
        self.stt_key = _key_field("", "Speech recognition API key")
        speech.addRow("STT API key (optional override)", self.stt_key)
        remove_stt = QPushButton("Remove selected STT override key")
        remove_stt.clicked.connect(self.remove_stt)
        speech.addRow("", remove_stt)
        stt_info = QLabel("Speech recognition is independent of chat. If no separate STT key is set, only a "
                          "saved key for the same provider is reused. Local recognition needs optional "
                          "faster-whisper; the multilingual model loads lazily and may download on first use. "
                          "Gemini Live remains Gemini-only.")
        stt_info.setWordWrap(True)
        speech_lay.insertWidget(1, stt_info)
        self.local_tts = QCheckBox("Use Windows / local text-to-speech (no Fish key required)")
        self.local_tts.setChecked(settings.local_tts)
        speech.addRow("Voice output", self.local_tts)
        self.fish_key = _key_field(self._placeholder(secrets.FISH, config.ENV_FISH_KEY), "Fish Audio API key")
        self.fish_voice = QLineEdit(settings.fish_voice_id)
        self.fish_voice.setAccessibleName("Fish Audio voice model ID")
        self.fish_voice.setPlaceholderText("Optional Fish Audio voice ID")
        speech.addRow("Fish Audio key (optional)", self.fish_key)
        speech.addRow("Fish voice model ID", self.fish_voice)
        self.live_key = _key_field(self._placeholder(secrets.GEMINI, config.ENV_GEMINI_KEY), "Gemini Live API key")
        speech.addRow("Gemini Live key (optional)", self.live_key)
        self.live_model = _models(config.LIVE_MODEL_CHOICES, settings.live_model, "Gemini Live model")
        speech.addRow("Gemini Live model", self.live_model)
        self.engine = _select({"converse": "Conversation: local / Fish voice + PC commands",
                               "live": "Gemini Live: Gemini voice, chat only"}, settings.voice_engine, "Voice engine")
        speech.addRow("Voice mode", self.engine)
        self.headphones = QCheckBox("I use headphones (allows Gemini Live interruption)")
        self.headphones.setChecked(settings.headphones)
        speech.addRow("", self.headphones)
        self.voice_effect = QCheckBox("Show animated waveform while JARVIS speaks")
        self.voice_effect.setChecked(getattr(settings, "voice_effect_enabled", True))
        speech.addRow("Speaking effect", self.voice_effect)
        self.speak = QCheckBox("Speak typed-chat replies")
        self.speak.setChecked(settings.speak_replies)
        speech.addRow("", self.speak)
        from ..system.clock import LANGUAGES
        self.response_language = _select({"auto": "Automatic (match the user)", **LANGUAGES},
                                         getattr(settings, "response_language", "auto"), "Language JARVIS answers in")
        self.response_language.setToolTip("The language JARVIS answers and speaks in. Automatic answers in the language you use.")
        speech.addRow("Language", self.response_language)

        assistant_lay, assistant = tab("Assistant / Mic")
        self.pc = QCheckBox("Allow PC actions (open apps, files, volume; no mouse/keyboard control)")
        self.pc.setChecked(settings.pc_control)
        self.pc.setAccessibleName("Allow PC control")
        assistant.addRow("", self.pc)
        self.auto_approve_sensitive = QCheckBox("Automatically approve downloads, installs, deletions and uninstalls")
        self.auto_approve_sensitive.setChecked(settings.auto_approve_sensitive)
        self.auto_approve_sensitive.setAccessibleName("Automatically approve sensitive actions")
        assistant.addRow("", self.auto_approve_sensitive)
        sensitive_hint = QLabel("When enabled, JARVIS performs these actions without asking. Use only if you accept accidental actions caused by noise or recognition errors.")
        sensitive_hint.setWordWrap(True)
        sensitive_hint.setObjectName("muted")
        assistant_lay.insertWidget(2, sensitive_hint)
        self.auto_arm_wake = QCheckBox("Arm Hi Jarvis automatically when JARVIS starts (no button press)")
        self.auto_arm_wake.setChecked(settings.auto_arm_wake)
        self.auto_arm_wake.setAccessibleName("Automatically arm Hi Jarvis")
        assistant.addRow("", self.auto_arm_wake)
        self.hide_until_wake = QCheckBox("Hide the JARVIS interface until I say Hi Jarvis")
        self.hide_until_wake.setChecked(settings.hide_until_wake)
        self.hide_until_wake.setAccessibleName("Hide interface until Hi Jarvis")
        assistant.addRow("", self.hide_until_wake)
        self.run_as_admin = QCheckBox("Run JARVIS as administrator (no prompts after the first start)")
        self.run_as_admin.setChecked(getattr(settings, "run_as_admin", True))
        self.run_as_admin.setAccessibleName("Run as administrator")
        assistant.addRow("", self.run_as_admin)
        self.check_updates = QCheckBox("Check for updates when JARVIS starts")
        self.check_updates.setChecked(getattr(settings, "check_updates", True))
        self.check_updates.setAccessibleName("Check for updates")
        assistant.addRow("", self.check_updates)
        self.mic_allowed = QCheckBox("Allow JARVIS to use the microphone (asked only once)")
        self.mic_allowed.setChecked(getattr(settings, "mic_allowed", False))
        self.mic_allowed.setAccessibleName("Allow microphone use")
        assistant.addRow("", self.mic_allowed)
        self.wake_on_name = QCheckBox('Wake on a plain "Jarvis" (besides Hi/Hey Jarvis and WAKE UP)')
        self.wake_on_name.setChecked(getattr(settings, "wake_on_name", True))
        self.wake_on_name.setAccessibleName("Wake on the name Jarvis")
        assistant.addRow("", self.wake_on_name)
        hide_hint = QLabel("JARVIS will keep local wake listening active in the background. "
                           "The HUD appears when Hi Jarvis / Hey Jarvis is detected, and also appears for an error or confirmation.")
        hide_hint.setWordWrap(True)
        hide_hint.setObjectName("muted")
        assistant_lay.insertWidget(2, hide_hint)
        warning = QLabel("PC control can send screen images to your selected vision provider and use the "
                         "mouse/keyboard, close applications, recycle files, and lock or shut down the PC. "
                         "Enable it only if you trust the selected provider.")
        warning.setWordWrap(True)
        assistant_lay.insertWidget(1, warning)
        self.wake_backend = _select({"auto": "Auto (detect installed backend)", "openwakeword": "openWakeWord",
                                    "vosk": "Vosk local phrase recognizer"}, settings.wake_backend, "Wake backend")
        assistant.addRow("Local wake recognizer", self.wake_backend)
        self.wake_model_path = QLineEdit(settings.wake_model_path)
        self.wake_model_path.setAccessibleName("Local wake model path")
        self.wake_model_path.setPlaceholderText("Optional Vosk model directory / wake model path")
        assistant.addRow("Wake model path", self.wake_model_path)
        self.mic_device = QComboBox()
        self.mic_device.setAccessibleName("Microphone input device")
        self.mic_device.setToolTip("Choose the input used when the next microphone stream starts. System default is used if the selected device is unavailable.")
        self._set_device_items(self.mic_device, [(-1, "Automatic (recommended, skips silent virtual mics)"),
                                                  (settings.mic_device, f"Selected microphone ({settings.mic_device})")],
                               settings.mic_device)
        mic_refresh = QPushButton("Refresh microphones")
        mic_refresh.setAccessibleName("Refresh microphone devices")
        mic_refresh.clicked.connect(self.refresh_microphones)
        mic_row = QHBoxLayout()
        mic_row.addWidget(self.mic_device, 1)
        mic_row.addWidget(mic_refresh)
        assistant.addRow("Microphone device", mic_row)
        self.camera_device = QComboBox()
        self.camera_device.setAccessibleName("Camera device")
        self.camera_device.setToolTip("Camera indices are probed only when Refresh cameras is pressed; the selected camera is used on the next preview.")
        self._set_device_items(self.camera_device, [(settings.camera_device, f"Camera {settings.camera_device}")],
                               settings.camera_device)
        camera_refresh = QPushButton("Refresh cameras")
        camera_refresh.setAccessibleName("Refresh camera devices")
        camera_refresh.setToolTip("Probe camera indices 0 through 5 now. No camera is opened at application startup.")
        camera_refresh.clicked.connect(self.refresh_cameras)
        camera_row = QHBoxLayout()
        camera_row.addWidget(self.camera_device, 1)
        camera_row.addWidget(camera_refresh)
        assistant.addRow("Camera device", camera_row)
        self.mic_threshold = QDoubleSpinBox()
        self.mic_threshold.setRange(0.001, 1.0)
        self.mic_threshold.setDecimals(3)
        self.mic_threshold.setSingleStep(0.005)
        self.mic_threshold.setValue(settings.mic_threshold)
        self.mic_threshold.setAccessibleName("Microphone speech threshold")
        self.mic_threshold.setToolTip("Ignore quiet breathing and background noise below this normalized speech level. Raise it if wake mode reacts to room noise; lower it if quiet speech is missed.")
        assistant.addRow("Microphone speech threshold", self.mic_threshold)
        self.barge_in_enabled = QCheckBox("Allow speaking over JARVIS (barge-in)")
        self.barge_in_enabled.setChecked(settings.barge_in_enabled)
        self.barge_in_enabled.setAccessibleName("Enable barge-in")
        assistant.addRow("Conversation interruption", self.barge_in_enabled)
        self.require_name_prefix = QCheckBox("Answer spoken requests only if they start with \"Jarvis\"")
        self.require_name_prefix.setChecked(settings.require_name_prefix)
        self.require_name_prefix.setAccessibleName("Require Jarvis name prefix for voice")
        assistant.addRow("Voice name gate", self.require_name_prefix)
        self.barge_in_threshold = QDoubleSpinBox()
        self.barge_in_threshold.setRange(0.05, 1.0)
        self.barge_in_threshold.setDecimals(3)
        self.barge_in_threshold.setSingleStep(0.01)
        self.barge_in_threshold.setValue(settings.barge_in_threshold)
        self.barge_in_threshold.setAccessibleName("Barge-in speech threshold")
        self.barge_in_threshold.setToolTip("Normalized local microphone level required to interrupt JARVIS; use headphones for the most reliable detection.")
        assistant.addRow("Barge-in threshold", self.barge_in_threshold)
        self.reduce = QCheckBox("Reduce motion (slower, calmer animations)")
        self.reduce.setChecked(settings.reduce_motion)
        assistant.addRow("", self.reduce)
        self.start_fullscreen = QCheckBox("Open JARVIS in full screen (F11 toggles; Alt+F4 closes)")
        self.start_fullscreen.setChecked(settings.start_fullscreen)
        assistant.addRow("", self.start_fullscreen)
        conversation_hint = QLabel("After one wake phrase or clicking CONVERSE, just speak normally. "
                                  "There is no five-second timeout. Say 'end conversation' / 'סיים שיחה' "
                                  "or click END CHAT to stop. Silence is not sent to the provider.")
        conversation_hint.setWordWrap(True)
        assistant_lay.insertWidget(1, conversation_hint)

        memory_lay, memory_form = tab("Memory / Project")
        self.memory_enabled = QCheckBox("Remember facts, preferences, ideas and open tasks between sessions")
        self.memory_enabled.setChecked(settings.memory_enabled)
        memory_form.addRow("", self.memory_enabled)
        self.memory_auto_extract = QCheckBox("Classify durable memories from conversations using the selected AI")
        self.memory_auto_extract.setChecked(settings.memory_auto_extract)
        memory_form.addRow("", self.memory_auto_extract)
        memory_hint = QLabel("Memories are saved locally in your user folder, not encrypted. Relevant memories "
                            "are included in AI requests. Automatic classification adds an API request after "
                            "a reply; disable it for explicit 'remember that' only. Keys/passwords are filtered. "
                            "CLEAR clears this chat only; use Manage memories to remove long-term data.")
        memory_hint.setWordWrap(True)
        memory_lay.insertWidget(1, memory_hint)
        manage_memory = QPushButton("Manage memories...")
        manage_memory.clicked.connect(self.manage_memories)
        memory_form.addRow("", manage_memory)
        self.project_path = QLineEdit(settings.project_path)
        self.project_path.setAccessibleName("Active project folder")
        self.project_path.setPlaceholderText("Choose the project folder JARVIS should inspect")
        memory_form.addRow("Project folder", self.project_path)
        browse_project = QPushButton("Choose project folder...")
        browse_project.clicked.connect(self.choose_project)
        memory_form.addRow("", browse_project)
        self.project_test_timeout = QSpinBox()
        self.project_test_timeout.setRange(10, 600)
        self.project_test_timeout.setValue(settings.project_test_timeout)
        memory_form.addRow("pytest timeout (seconds)", self.project_test_timeout)
        project_hint = QLabel("'test my project' / 'בדוק את הפרויקט' scans this selected folder and runs pytest. "
                             "Tests execute project code; use trusted projects and enable PC control. "
                             "The current project interpreter (.venv, if present) is used. No automatic code edits.")
        project_hint.setWordWrap(True)
        memory_lay.insertWidget(2, project_hint)

        github_lay, github = tab("GitHub")
        github_info = QLabel("GitHub integration uses an existing authenticated gh CLI or the Manus GitHub connector. "
                             "JARVIS never asks for, stores or accepts a GitHub token, and never runs gh auth login. "
                             "Enable this only when you want repository listing and confirmed cloning.")
        github_info.setWordWrap(True)
        github_lay.insertWidget(1, github_info)
        self.github_enabled = QCheckBox("Enable GitHub integration")
        self.github_enabled.setChecked(settings.github_enabled)
        self.github_enabled.setAccessibleName("Enable GitHub integration")
        github.addRow("", self.github_enabled)
        self.github_workspace = QLineEdit(settings.github_workspace)
        self.github_workspace.setAccessibleName("GitHub clone workspace")
        self.github_workspace.setPlaceholderText("Existing absolute folder used as the default clone workspace")
        github.addRow("Clone workspace", self.github_workspace)
        browse_github = QPushButton("Choose workspace folder...")
        browse_github.clicked.connect(self.choose_github_workspace)
        github.addRow("", browse_github)
        self.github_status_btn = QPushButton("Check existing GitHub login")
        self.github_status_btn.clicked.connect(self.check_github_status)
        github.addRow("", self.github_status_btn)
        github_hint = QLabel("The check only runs gh auth status against github.com. It does not connect, log in, "
                            "change credentials or perform repository operations.")
        github_hint.setWordWrap(True)
        github_hint.setObjectName("muted")
        github_lay.insertWidget(2, github_hint)

        briefing_lay, briefing_form = tab("Daily Briefing")
        self.briefing_enabled = QCheckBox("Show a daily briefing while JARVIS is running")
        self.briefing_enabled.setChecked(settings.briefing_enabled)
        briefing_form.addRow("", self.briefing_enabled)
        self.briefing_time = QLineEdit(settings.briefing_time)
        self.briefing_time.setAccessibleName("Daily briefing local time HH:MM")
        self.briefing_time.setPlaceholderText("08:00 or 18:00 — local time, HH:MM")
        briefing_form.addRow("Daily local time", self.briefing_time)
        self.briefing_include_mail = QCheckBox("Include important inbox headers (requires configured IMAP)")
        self.briefing_include_mail.setChecked(settings.briefing_include_mail)
        briefing_form.addRow("", self.briefing_include_mail)
        briefing_hint = QLabel("One briefing per local calendar day: system status, changed files in the selected "
                              "project, open remembered tasks, and important emails (heuristic ranking). "
                              "JARVIS must be running. If closed at the scheduled time, today's briefing "
                              "appears on the next opening after that time. Type 'daily briefing' / 'סיכום יומי' "
                              "for an immediate report. Scheduling does not start Windows or the app.")
        briefing_hint.setWordWrap(True)
        briefing_lay.insertWidget(1, briefing_hint)

        email_lay, email = tab("Email (optional)")
        email_hint = QLabel("Optional read-only IMAP over SSL (port 993). JARVIS can read inbox messages; "
                            "it does not send, delete, move, or mark messages as read. Use an app password "
                            "if your email service requires one. Leave blank to disable account access.")
        email_hint.setWordWrap(True)
        email_lay.insertWidget(1, email_hint)
        self.imap_host = QLineEdit(settings.imap_host)
        self.imap_host.setPlaceholderText("imap.example.com — host name only")
        self.imap_host.setAccessibleName("Read-only IMAP SSL host")
        self.imap_user = QLineEdit(settings.imap_user)
        self.imap_user.setAccessibleName("Read-only IMAP account username")
        self.imap_password = _key_field(self._placeholder(secrets.EMAIL_PASSWORD, "JARVIS_IMAP_PASSWORD"),
                                        "Read-only IMAP password")
        self.imap_folder = QLineEdit(settings.imap_folder)
        self.imap_folder.setAccessibleName("Read-only IMAP folder")
        email.addRow("IMAP SSL host (optional)", self.imap_host)
        email.addRow("IMAP username", self.imap_user)
        email.addRow("IMAP app password", self.imap_password)
        email.addRow("Read-only folder", self.imap_folder)
        self.email_watch = QCheckBox("Notify about new inbox messages while JARVIS is open (read-only)")
        self.email_watch.setChecked(settings.email_watch)
        email.addRow("", self.email_watch)
        self.email_poll_seconds = QSpinBox()
        self.email_poll_seconds.setRange(30, 3600)
        self.email_poll_seconds.setValue(settings.email_poll_seconds)
        email.addRow("Inbox check interval (seconds)", self.email_poll_seconds)
        remove_email = QPushButton("Remove saved email password")
        remove_email.clicked.connect(self.remove_email)
        email.addRow("", remove_email)

        apps_lay, apps_form = tab("Connected Apps")
        apps_intro = QLabel("Connect accounts and desktop services. A service is marked available only when JARVIS has a real local connection path; additional apps require provider-specific OAuth/API setup.")
        apps_intro.setWordWrap(True)
        apps_intro.setObjectName("muted")
        apps_lay.insertWidget(1, apps_intro)
        app_cards = [
            ("GitHub", "Existing gh / GitHub connector", "SUPPORTED", "GitHub"),
            ("Email / Gmail", "Read-only IMAP; Gmail OAuth is not included", "SUPPORTED · IMAP", "Email"),
            ("Google Calendar", "Google OAuth Desktop client and user consent required", "NOT CONNECTED", ""),
            ("Google Drive", "Google OAuth Desktop client and user consent required", "NOT CONNECTED", ""),
            ("Microsoft Outlook / Calendar", "Microsoft Graph delegated OAuth required", "NOT CONNECTED", ""),
            ("OneDrive", "Microsoft Graph delegated OAuth required", "NOT CONNECTED", ""),
            ("Slack", "Slack app registration and workspace OAuth required", "NOT CONNECTED", ""),
            ("Discord", "Bot/OAuth app required; personal-account automation is prohibited", "NOT CONNECTED", ""),
            ("Telegram Personal", "MTProto API ID/hash and account sign-in required", "NOT CONNECTED", ""),
            ("Notion", "Workspace token or per-user OAuth required", "NOT CONNECTED", ""),
            ("Todoist", "Personal API token or OAuth required", "NOT CONNECTED", ""),
            ("Trello", "API key + user token or OAuth required", "NOT CONNECTED", ""),
            ("Dropbox", "OAuth PKCE desktop app required", "NOT CONNECTED", ""),
            ("Zoom", "Zoom Marketplace OAuth PKCE app required", "NOT CONNECTED", ""),
        ]
        self._app_navigation_targets = {name: index for index, name in enumerate(("AI Providers", "Voice & Audio", "General", "Memory & Workspace", "GitHub", "Automation & Presence", "Email", "Connected Apps"))}
        for name, detail, state, destination in app_cards:
            card = QWidget()
            card.setObjectName("appConnectionCard")
            card.setStyleSheet("QWidget#appConnectionCard { background: rgba(7,21,34,220); border: 1px solid #1d4054; border-radius: 7px; }")
            row = QHBoxLayout(card)
            info_col = QVBoxLayout()
            title_lbl = QLabel(name)
            title_lbl.setStyleSheet("font-size:15px;font-weight:600;color:#c7fbff")
            desc_lbl = QLabel(detail)
            desc_lbl.setWordWrap(True)
            desc_lbl.setObjectName("muted")
            info_col.addWidget(title_lbl)
            info_col.addWidget(desc_lbl)
            row.addLayout(info_col, 1)
            status_lbl = QLabel(state)
            status_lbl.setObjectName("mono")
            row.addWidget(status_lbl)
            btn = QPushButton("Manage" if destination else "Not available yet")
            if not destination:
                btn.setEnabled(False)
                btn.setToolTip("The account authorization and API actions for this service are not implemented in this build.")
            else:
                btn.clicked.connect(lambda _checked=False, app=destination: self._manage_connection(app))
            row.addWidget(btn)
            apps_lay.addWidget(card)
        apps_lay.addStretch(1)
        self.settings_nav.currentRowChanged.connect(tabs.setCurrentIndex)
        self.settings_nav.setCurrentRow(0)
        self.settings_search.textChanged.connect(self._filter_settings)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setAccessibleName("Settings status")
        lay.addWidget(self.status)
        row = QHBoxLayout()
        self.save_btn = QPushButton("Save")
        self.save_btn.setObjectName("primary")
        self.test_btn = QPushButton("Test chat connection")
        self.remove_btn = QPushButton("Remove chat key")
        self.remove_btn.setObjectName("danger")
        close = QPushButton("Close")
        for button in (self.save_btn, self.test_btn, self.remove_btn):
            row.addWidget(button)
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)
        self.save_btn.setDefault(True)
        self.save_btn.clicked.connect(self.save)
        self.test_btn.clicked.connect(self.test)
        self.remove_btn.clicked.connect(self.remove_gemini)
        close.clicked.connect(self.close)
        self.test_done.connect(self._on_test)
        self.ollama_done.connect(self._on_ollama_done)
        self.provider.currentIndexChanged.connect(self._provider_changed)
        self.stt_provider.currentIndexChanged.connect(self._stt_changed)
        self.endpoint.textEdited.connect(self._endpoint_changed)
        self._provider_changed(initial=True)
        self._stt_changed(initial=True)
        self._refresh_status()

    def _manage_connection(self, app: str) -> None:
        if app in {"GitHub", "Email"}:
            self._navigate_to(app)
            return
        details = {
        }
        QMessageBox.information(self, app, details.get(app, "This connection uses an existing local integration."))

    def _navigate_to(self, page: str) -> None:
        row = self._app_navigation_targets.get(page)
        if row is not None:
            self.settings_nav.setCurrentRow(row)

    def _filter_settings(self, query: str) -> None:
        needle = query.strip().casefold()
        for index in range(self.settings_nav.count()):
            item = self.settings_nav.item(index)
            item.setHidden(bool(needle) and needle not in item.text().casefold())
        current = self.settings_nav.currentItem()
        if current is None or current.isHidden():
            for index in range(self.settings_nav.count()):
                if not self.settings_nav.item(index).isHidden():
                    self.settings_nav.setCurrentRow(index)
                    break

    def choose_project(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose active project", self.project_path.text())
        if path:
            self.project_path.setText(path)

    def choose_github_workspace(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Choose GitHub clone workspace", self.github_workspace.text())
        if path:
            self.github_workspace.setText(path)

    def check_github_status(self) -> None:
        if not self.github_enabled.isChecked():
            self._say("Enable GitHub integration first; no login action was attempted.")
            return
        from ..system import github_tools
        self.github_status_btn.setEnabled(False)
        self._say("Checking existing GitHub CLI authentication...", ok=True)

        def run():
            try:
                result = github_tools.status()
                self.test_done.emit("GitHub: " + result.get("message", "status checked"), bool(result.get("authenticated")))
            except github_tools.GitHubError as exc:
                self.test_done.emit(str(exc), False)
            finally:
                self.github_status_btn.setEnabled(True)

        threading.Thread(target=run, daemon=True).start()

    def manage_memories(self) -> None:
        from .memory_dialog import MemoryDialog
        MemoryDialog(self).exec()

    def _save_before_close(self) -> bool:
        pending_keys = any(w.text().strip() for w in
                           (self.chat_key, self.live_key, self.stt_key, self.fish_key, self.imap_password))
        if self._snapshot() != self.settings or pending_keys:
            self.save()
            if self._snapshot() != self.settings or any(w.text().strip() for w in
                    (self.chat_key, self.live_key, self.stt_key, self.fish_key, self.imap_password)):
                return False
        return True

    def reject(self) -> None:
        if self._save_before_close():
            super().reject()

    def closeEvent(self, event) -> None:
        # Close, X and Escape all persist edits, or keep validation errors visible.
        if not self._save_before_close():
            event.ignore()
            return
        super().closeEvent(event)

    @staticmethod
    def _placeholder(name: str, env: str = "") -> str:
        env = env or secrets.env_name(name)
        if env and os.environ.get(env, "").strip():
            return f"Using environment variable {env}"
        return "Saved — enter a new key to replace it" if secrets.has_secret(name) else "Not set — paste your key here"

    def _chat_secret(self) -> str:
        endpoint = self.endpoint.text()
        try:
            endpoint = validate_base_url(endpoint)
        except errors.ProviderError:
            pass  # placeholder while editing; save() separately rejects invalid endpoints
        return secrets.provider_secret_name(self.provider.currentData(), endpoint)

    def _provider_changed(self, _index=None, *, initial=False) -> None:
        provider = self.provider.currentData()
        if not initial:
            self._chat_models[self._last_chat] = self.text_model.currentText()
            self._chat_endpoints[self._last_chat] = self.endpoint.text()
            self.chat_key.clear()  # never carry a pending key into a different provider
            self.text_model.clear()
            self.text_model.addItem(config.PROVIDER_MODEL_DEFAULTS[provider])
            self.text_model.setCurrentText(self._chat_models.get(provider, config.PROVIDER_MODEL_DEFAULTS[provider]))
            self.vision.setChecked(provider not in {"groq", "ollama", "custom"})
        self._last_chat = provider
        editable = provider in {"custom", "ollama"}
        base = self._chat_endpoints.get(provider, "") if editable else ""
        self.endpoint.setText(base or config.PROVIDER_BASE_URLS[provider])
        self.endpoint.setReadOnly(not editable)
        self.ollama_refresh.setEnabled(provider == "ollama")
        self.ollama_refresh.setText("Refresh Ollama models" if provider == "ollama" else "Detect local Ollama models")
        self.chat_key.setPlaceholderText(self._placeholder(self._chat_secret()))
        self.chat_key.setAccessibleName(f"{config.CHAT_PROVIDERS[provider]} API key")

    def _endpoint_changed(self, _text) -> None:
        self.chat_key.clear()
        self.chat_key.setPlaceholderText(self._placeholder(self._chat_secret()))

    def _stt_changed(self, _index=None, *, initial=False) -> None:
        provider = self.stt_provider.currentData()
        if not initial:
            self._stt_models[self._last_stt] = self.stt_model.currentText()
            self.stt_key.clear()
            self.stt_model.clear()
            self.stt_model.addItem(config.STT_MODEL_DEFAULTS[provider])
            self.stt_model.setCurrentText(self._stt_models.get(provider, config.STT_MODEL_DEFAULTS[provider]))
        self._last_stt = provider
        self.stt_key.setEnabled(provider != "local")
        if provider == "local":
            self.stt_key.setPlaceholderText("Local recognition uses no API key")
        else:
            self.stt_key.setPlaceholderText(self._placeholder(secrets.stt_secret_name(provider)) +
                                           "; blank keeps/falls back to same-provider key")

    def _say(self, text: str, ok: bool = False) -> None:
        self.status.setObjectName("okmsg" if ok else "error")
        self.status.setStyleSheet("")
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)
        self.status.setText(text)

    def _refresh_status(self) -> None:
        router = ProviderRouter(self.settings)
        self.status.setObjectName("muted")
        self.status.setText(f"Chat: {'configured' if router.ready() else 'not configured'}. "
                            f"Speech recognition: {'configured' if router.stt_ready() else 'not configured'}. "
                            "Readiness does not verify network access or model availability.")

    def _snapshot(self) -> config.Settings:
        provider = self.provider.currentData()
        return replace(self.settings, chat_provider=provider,
                       api_base_url=self.endpoint.text().strip() if provider in {"custom", "ollama"} else "",
                       text_model=self.text_model.currentText().strip(), live_model=self.live_model.currentText().strip(),
                       vision_enabled=self.vision.isChecked(), stt_provider=self.stt_provider.currentData(),
                       stt_model=self.stt_model.currentText().strip(), local_tts=self.local_tts.isChecked(),
                       fish_voice_id=self.fish_voice.text().strip(), speak_replies=self.speak.isChecked(),
                       voice_effect_enabled=self.voice_effect.isChecked(),
                       response_language=self.response_language.currentData(),
                       pc_control=self.pc.isChecked(),
                       auto_approve_sensitive=self.auto_approve_sensitive.isChecked(),
                       headphones=self.headphones.isChecked(),
                       auto_arm_wake=self.auto_arm_wake.isChecked(),
                       hide_until_wake=self.hide_until_wake.isChecked(),
                       wake_on_name=self.wake_on_name.isChecked(),
                       mic_allowed=self.mic_allowed.isChecked(),
                       run_as_admin=self.run_as_admin.isChecked(),
                       check_updates=self.check_updates.isChecked(),
                       voice_engine=self.engine.currentData(), reduce_motion=self.reduce.isChecked(),
                       wake_backend=self.wake_backend.currentData(), wake_model_path=self.wake_model_path.text().strip(),
                       mic_device=int(self.mic_device.currentData()), camera_device=int(self.camera_device.currentData()),
                       mic_threshold=self.mic_threshold.value(), imap_host=self.imap_host.text().strip(),
                       barge_in_enabled=self.barge_in_enabled.isChecked(), require_name_prefix=self.require_name_prefix.isChecked(), barge_in_threshold=self.barge_in_threshold.value(),
                       imap_user=self.imap_user.text().strip(), imap_folder=self.imap_folder.text().strip() or "INBOX",
                       email_watch=self.email_watch.isChecked(), email_poll_seconds=self.email_poll_seconds.value(),
                       start_fullscreen=self.start_fullscreen.isChecked(),
                       memory_enabled=self.memory_enabled.isChecked(), memory_auto_extract=self.memory_auto_extract.isChecked(),
                       project_path=self.project_path.text().strip(), project_test_timeout=self.project_test_timeout.value(),
                       briefing_enabled=self.briefing_enabled.isChecked(), briefing_time=self.briefing_time.text().strip(),
                       briefing_include_mail=self.briefing_include_mail.isChecked(),
                       github_enabled=self.github_enabled.isChecked(),
                       github_workspace=self.github_workspace.text().strip())

    @staticmethod
    def _set_device_items(combo: QComboBox, items: list[tuple[int, str]], selected: int) -> None:
        combo.blockSignals(True)
        combo.clear()
        seen = set()
        for index, label in items:
            if index not in seen:
                combo.addItem(label, int(index))
                seen.add(index)
        pos = combo.findData(int(selected))
        if pos < 0:
            combo.addItem(f"Selected device {selected} (unavailable; fallback on start)", int(selected))
            pos = combo.count() - 1
        combo.setCurrentIndex(pos)
        combo.blockSignals(False)

    def refresh_microphones(self) -> None:
        found, _default_index = devices.enumerate_input_devices()
        selected = int(self.mic_device.currentData())
        items = [(-1, "Automatic (recommended, skips silent virtual mics)")]
        items.extend((item.index, f"{item.index}: {item.name}") for item in found)
        self._set_device_items(self.mic_device, items, selected)
        self._say("No microphone devices found; System default remains available." if not found
                  else f"Found {len(found)} microphone device(s).", ok=bool(found))

    def refresh_cameras(self) -> None:
        found = devices.probe_camera_devices()
        selected = int(self.camera_device.currentData())
        items = [(item.index, f"{item.index}: {item.name}") for item in found]
        self._set_device_items(self.camera_device, items or [(selected, f"Camera {selected}")], selected)
        self._say("No cameras found; the saved index will be tried when preview starts." if not found
                  else f"Found {len(found)} camera device(s).", ok=bool(found))

    def refresh_ollama_models(self) -> None:
        """Discover models without invoking a shell command or blocking the Qt thread."""
        if self.provider.currentData() != "ollama":
            self._say("Select Ollama as the chat provider before refreshing its models.")
            return
        endpoint = self.endpoint.text().strip()
        self.ollama_refresh.setEnabled(False)
        self._say("Checking the local Ollama server (no API key is used)...", ok=True)

        def run() -> None:
            try:
                models = ollama.list_models(endpoint)
                self.ollama_done.emit(models, "")
            except errors.ProviderError as exc:
                self.ollama_done.emit([], exc.message)
            except Exception:
                self.ollama_done.emit([], "Local Ollama model detection failed unexpectedly.")

        threading.Thread(target=run, daemon=True).start()

    def _on_ollama_done(self, models: list[str], error: str) -> None:
        self.ollama_refresh.setEnabled(self.provider.currentData() == "ollama")
        if error:
            self._say(error)
            return
        current = self.text_model.currentText().strip()
        self.text_model.blockSignals(True)
        self.text_model.clear()
        self.text_model.addItems(models)
        self.text_model.setCurrentText(current if current in models else models[0])
        self.text_model.blockSignals(False)
        self._chat_models["ollama"] = self.text_model.currentText()
        self._say(f"Found {len(models)} local Ollama model(s). Vision support is not inferred; choose a vision-capable model yourself.", ok=True)

    def save(self) -> None:
        candidate = self._snapshot()
        models = [candidate.text_model, candidate.live_model]
        if candidate.stt_provider != "local":
            models.append(candidate.stt_model)
        if any(not MODEL_RE.fullmatch(model) for model in models) or not candidate.stt_model:
            self._say("Model IDs may only contain letters, digits, dots, dashes, underscores, slashes and colons.")
            return
        if candidate.fish_voice_id and not re.fullmatch(r"[A-Za-z0-9_\-]{4,80}", candidate.fish_voice_id):
            self._say("The Fish voice model ID looks invalid.")
            return
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", candidate.briefing_time):
            self._say("Daily briefing time must be HH:MM, from 00:00 to 23:59.")
            return
        if candidate.project_path:
            from pathlib import Path
            if not Path(candidate.project_path).expanduser().is_dir():
                self._say("Choose an existing project directory.")
                return
        if candidate.github_workspace:
            from pathlib import Path
            workspace = Path(candidate.github_workspace).expanduser()
            if not workspace.is_absolute() or not workspace.is_dir():
                self._say("Choose an existing absolute GitHub workspace directory.")
                return
        try:
            validate_base_url(self.endpoint.text())
        except errors.ProviderError as exc:
            self._say(exc.message)
            return
        if candidate.imap_host and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.\-]*", candidate.imap_host):
            self._say("Enter an IMAP SSL host name only, without a URL, port or password.")
            return
        if candidate.email_watch and not (candidate.imap_host and candidate.imap_user and
                                           (self.imap_password.text().strip() or secrets.has_secret(secrets.EMAIL_PASSWORD))):
            self._say("Inbox notifications need an IMAP SSL host, username and saved/app password.")
            return
        # Detect duplicate edits to the same Gemini credential, rather than overwrite silently.
        if candidate.chat_provider == "gemini" and self.chat_key.text().strip() and self.live_key.text().strip() and \
                self.chat_key.text().strip() != self.live_key.text().strip():
            self._say("Gemini chat and Live share one provider key. Enter the same key or leave one field blank.")
            return
        updates = [(self._chat_secret(), self.chat_key), (secrets.GEMINI, self.live_key),
                   (secrets.FISH, self.fish_key), (secrets.EMAIL_PASSWORD, self.imap_password)]
        if candidate.stt_provider != "local":
            updates.append((secrets.stt_secret_name(candidate.stt_provider), self.stt_key))
        try:
            for name, field in updates:
                if field.text().strip():
                    secrets.set_secret(name, field.text())
        except secrets.SecretStoreError as exc:
            self._say(f"NOT saved: {exc} Check Windows Credential Manager. Earlier keys may already have been saved.")
            return
        try:
            candidate.save()
        except OSError:
            self._say("Keys were saved, but the other settings file could not be written.")
            return
        self.settings.__dict__.update(candidate.__dict__)  # retain instance for live controller/router
        for name, field in updates:
            field.clear()
            field.setPlaceholderText(self._placeholder(name))
        self._stt_changed(initial=True)
        self.changed = True
        self._say("Settings saved. Entered keys/passwords were verified in secure storage.", ok=True)

    def remove_gemini(self) -> None:
        """Legacy slot name; removes only the currently selected chat provider key."""
        name = self._chat_secret()
        secrets.delete_secret(name)
        self.chat_key.clear()
        self.chat_key.setPlaceholderText(self._placeholder(name))
        self.changed = True
        self._say("Key could not be removed (an environment override may be set)." if secrets.has_secret(name)
                  else "Selected chat key removed.", ok=not secrets.has_secret(name))

    def remove_stt(self) -> None:
        provider = self.stt_provider.currentData()
        if provider == "local":
            self._say("Local speech recognition has no API key.", ok=True)
            return
        name = secrets.stt_secret_name(provider)
        secrets.delete_secret(name)
        self.stt_key.clear()
        self._stt_changed(initial=True)
        self.changed = True
        if secrets.has_secret(name):
            self._say("STT override could not be removed (an environment override may be set).")
        else:
            self._say("STT override removed; a same-provider chat key may still be used.", ok=True)

    def remove_email(self) -> None:
        secrets.delete_secret(secrets.EMAIL_PASSWORD)
        self.imap_password.clear()
        self.imap_password.setPlaceholderText(self._placeholder(secrets.EMAIL_PASSWORD))
        self.changed = True
        self._say("Email password could not be removed (an environment override may be set)."
                  if secrets.has_secret(secrets.EMAIL_PASSWORD) else "Email password removed.",
                  ok=not secrets.has_secret(secrets.EMAIL_PASSWORD))

    def test(self) -> None:
        candidate = self._snapshot()
        router = ProviderRouter(candidate)
        if not router.ready():
            self._say("Save a key for the selected chat provider first, and check the model/base URL. Ollama needs no key.")
            return
        key, model = router.api_key(), candidate.text_model
        self.test_btn.setEnabled(False)
        self._say("Testing selected chat provider...", ok=True)

        def run():
            try:
                router.generate(key, model, [{"role": "user", "text": "Reply with the single word: ready"}])
                self.test_done.emit(f"Chat connection OK with model {model}.", True)
            except errors.ProviderError as exc:
                self.test_done.emit(exc.message, False)
            except Exception:
                self.test_done.emit("The test failed unexpectedly.", False)

        threading.Thread(target=run, daemon=True).start()

    def _on_test(self, msg: str, ok: bool) -> None:
        self.test_btn.setEnabled(True)
        self._say(msg, ok=ok)
