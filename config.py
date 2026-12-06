"""Non-secret settings stored per user (JSON in %APPDATA%\\JARVIS on Windows)."""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import tempfile
from dataclasses import asdict, dataclass, fields
from pathlib import Path

APP_NAME = "JARVIS"
ENV_GEMINI_KEY = "JARVIS_GEMINI_API_KEY"
ENV_FISH_KEY = "JARVIS_FISH_API_KEY"
ENV_FISH_VOICE = "JARVIS_FISH_VOICE_ID"
ENV_TEXT_MODEL = "JARVIS_GEMINI_TEXT_MODEL"
ENV_LIVE_MODEL = "JARVIS_GEMINI_LIVE_MODEL"

# Verified official sources and lifecycle caveats: docs/providers-sources.md.
DEFAULT_TEXT_MODEL = "gemini-3.6-flash"
DEFAULT_LIVE_MODEL = "gemini-2.5-flash-native-audio-preview-12-2025"
TEXT_MODEL_CHOICES = [DEFAULT_TEXT_MODEL, "gemini-2.5-flash", "gemini-2.5-flash-lite"]
LIVE_MODEL_CHOICES = [DEFAULT_LIVE_MODEL]
CHAT_PROVIDERS = {
    "gemini": "Google Gemini", "openai": "OpenAI / ChatGPT API",
    "xai": "xAI / Grok", "groq": "Groq", "anthropic": "Anthropic / Claude",
    "openrouter": "OpenRouter", "cerebras": "Cerebras", "ollama": "Ollama (local)",
    "custom": "Custom OpenAI-compatible API",
}
PROVIDER_BASE_URLS = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "openai": "https://api.openai.com/v1", "xai": "https://api.x.ai/v1",
    "groq": "https://api.groq.com/openai/v1", "anthropic": "https://api.anthropic.com/v1",
    "openrouter": "https://openrouter.ai/api/v1", "cerebras": "https://api.cerebras.ai/v1", "ollama": "http://localhost:11434/v1",
    "custom": "",
}
PROVIDER_MODEL_DEFAULTS = {
    "gemini": DEFAULT_TEXT_MODEL, "openai": "gpt-5.4-mini", "xai": "grok-4.7",
    "groq": "openai/gpt-oss-20b", "anthropic": "claude-haiku-5-5",
    "openrouter": "openai/gpt-5.4-mini", "cerebras": "llama-4-scout-17b-16e-instruct", "ollama": "gemma4:12b", "custom": "",
}
STT_PROVIDERS = {"gemini": "Gemini audio understanding", "openai": "OpenAI transcription",
                 "groq": "Groq Whisper", "local": "Local faster-whisper (optional)"}
STT_MODEL_DEFAULTS = {"gemini": DEFAULT_TEXT_MODEL, "openai": "gpt-transcribe",
                      "groq": "whisper-large-v3-turbo", "local": "small"}


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    p = Path(base) / APP_NAME
    p.mkdir(parents=True, exist_ok=True)
    return p


@dataclass
class Settings:
    text_model: str = DEFAULT_TEXT_MODEL
    live_model: str = DEFAULT_LIVE_MODEL
    chat_provider: str = "gemini"
    api_base_url: str = ""             # only custom/Ollama; built-in cloud endpoints are pinned
    vision_enabled: bool = True        # opt-in model capability; provider may still reject it
    stt_provider: str = "gemini"       # never inferred from the selected chat provider
    stt_model: str = DEFAULT_TEXT_MODEL
    local_tts: bool = True
    voice_effect_enabled: bool = True
    fish_voice_id: str = ""
    speak_replies: bool = True
    response_language: str = "auto"  # auto (match the user), en, zh, hi, es, fr
    reduce_motion: bool = False
    pc_control: bool = True            # PC actions work without asking (turn off in Settings)
    auto_approve_sensitive: bool = True  # user explicitly requested no confirmation prompts
    voice_engine: str = "converse"
    headphones: bool = False
    auto_arm_wake: bool = True         # start local Hi/Hey Jarvis standby after the HUD loads
    hide_until_wake: bool = False      # hide the HUD after startup until a local wake phrase is heard
    wake_auto_converse: bool = True
    check_updates: bool = True         # ask GitHub Releases for a newer version at startup
    run_as_admin: bool = True          # start elevated (one UAC prompt, then a scheduled task, no prompts)
    mic_allowed: bool = True           # microphone works without asking (turn off in Settings)
    setup_complete: bool = False       # first-run setup wizard finished
    terms_version: str = ""            # accepted terms of use version
    wake_on_name: bool = True          # a plain "Jarvis" also wakes (besides Hi/Hey Jarvis and WAKE UP)
    wake_backend: str = "auto"
    wake_model_path: str = ""
    mic_device: int = -1             # sounddevice input index; -1 means system default
    camera_device: int = 0           # OpenCV camera index
    mic_threshold: float = 0.08
    barge_in_enabled: bool = True
    require_name_prefix: bool = True   # spoken input is ignored unless it starts with "Jarvis"
    barge_in_threshold: float = 0.30
    imap_host: str = ""
    imap_user: str = ""
    imap_folder: str = "INBOX"
    email_watch: bool = False
    email_poll_seconds: int = 180
    start_fullscreen: bool = True
    telemetry_visible: bool = True
    memory_enabled: bool = True
    memory_auto_extract: bool = True
    project_path: str = ""
    project_test_timeout: int = 120
    briefing_enabled: bool = True
    briefing_time: str = "08:00"
    briefing_include_mail: bool = True
    github_enabled: bool = False
    github_workspace: str = ""

    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        path = config_dir() / "settings.json"
        legacy = False
        for candidate in (path, path.with_suffix(".json.bak")):
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    continue
                legacy = "chat_provider" not in data
                for f in fields(cls):
                    value = data.get(f.name)
                    default = getattr(s, f.name)
                    if type(value) is type(default):
                        setattr(s, f.name, value)
                    elif type(default) is float and type(value) is int:
                        setattr(s, f.name, float(value))
                break
            except (OSError, ValueError):
                continue
        # Migrate only old application defaults; custom model IDs are untouched.
        if legacy and s.chat_provider == "gemini" and s.text_model in {"gemini-3.8-flash", "gemini-3.5-flash"}:
            s.text_model = DEFAULT_TEXT_MODEL
        if legacy and s.live_model in {"gemini-3.8-live", "gemini-3.8-live-extended-thinking"}:
            s.live_model = DEFAULT_LIVE_MODEL
        if not math.isfinite(s.mic_threshold) or not 0 < s.mic_threshold <= 1:
            s.mic_threshold = cls().mic_threshold
        if s.mic_device < -1:
            s.mic_device = cls().mic_device
        if s.camera_device < 0:
            s.camera_device = cls().camera_device
        if not math.isfinite(s.barge_in_threshold) or not 0 < s.barge_in_threshold <= 1:
            s.barge_in_threshold = cls().barge_in_threshold
        # A valid user-selected threshold must survive reopening unchanged.
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", s.briefing_time):
            s.briefing_time = cls().briefing_time
        s.project_test_timeout = max(10, min(600, s.project_test_timeout))
        if s.response_language not in {"auto", "en", "zh", "hi", "es", "fr"}:   # "he" was removed
            s.response_language = "auto"
        if s.wake_backend not in {"auto", "openwakeword", "vosk"}:
            s.wake_backend = "auto"
        if s.github_workspace:
            try:
                s.github_workspace = str(Path(s.github_workspace).expanduser())
            except (TypeError, ValueError):
                s.github_workspace = ""
        # Legacy development override applies only to Gemini chat, not unrelated APIs.
        if s.chat_provider == "gemini":
            s.text_model = os.environ.get(ENV_TEXT_MODEL, s.text_model) or DEFAULT_TEXT_MODEL
        s.live_model = os.environ.get(ENV_LIVE_MODEL, s.live_model) or DEFAULT_LIVE_MODEL
        s.fish_voice_id = os.environ.get(ENV_FISH_VOICE, s.fish_voice_id)
        return s

    def save(self) -> None:
        """Atomic replacement: an interrupted save cannot truncate settings."""
        path = config_dir() / "settings.json"
        payload = json.dumps(asdict(self), indent=2, ensure_ascii=False, allow_nan=False)
        fd, tmp = tempfile.mkstemp(prefix="settings-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            if path.exists():
                try:
                    old = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(old, dict):
                        shutil.copy2(path, path.with_suffix(".json.bak"))
                except (OSError, ValueError):
                    pass
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
