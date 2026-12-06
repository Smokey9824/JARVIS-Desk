"""Provider-neutral adapter preserving the Gemini function call contract.

Create ProviderRouter(settings). generate(key, model, history, **kwargs) and
 generate_with_image(key, model, prompt, jpeg, **kwargs) accept existing calls.
transcribe_wav(key, model, wav, **kwargs) intentionally ignores its legacy key
and model arguments: only settings.stt_provider/stt_model and stt_key() decide
where speech goes. This prevents accidentally sending a chat key to another API.
All functions block; call from workers. Gemini is delegated dynamically so
monkeypatches of providers.gemini_text.generate continue to work.
"""
from __future__ import annotations

import importlib.util
import io
import threading
from typing import Callable

import httpx

from .. import config, secrets_store as secrets
from . import compatible, errors, gemini_text
from .errors import ProviderError

MAX_ATTEMPTS = gemini_text.MAX_ATTEMPTS
CapabilityError = compatible.CapabilityError


class ProviderRouter:
    MAX_ATTEMPTS = MAX_ATTEMPTS

    def __init__(self, settings: config.Settings):
        self.settings = settings
        self._whisper = None
        self._whisper_model = ""
        self._whisper_lock = threading.Lock()

    @property
    def provider(self) -> str:
        return self.settings.chat_provider.strip().lower()

    @property
    def name(self) -> str:
        return config.CHAT_PROVIDERS.get(self.provider, "Unknown provider")

    def base_url(self) -> str:
        if self.provider not in config.CHAT_PROVIDERS:
            raise CapabilityError("Unknown chat provider. Choose a supported provider in Settings.")
        configured = self.settings.api_base_url.strip()
        base = configured if self.provider in {"custom", "ollama"} and configured else config.PROVIDER_BASE_URLS[self.provider]
        return compatible.validate_base_url(base)

    def secret_name(self) -> str:
        return secrets.provider_secret_name(self.provider, self.base_url())

    def api_key(self) -> str:
        try:
            return secrets.get_secret(self.secret_name())
        except (ProviderError, secrets.SecretStoreError):
            return ""

    def stt_key(self) -> str:
        """Prefer STT-specific key; fallback only to the SAME provider's chat key."""
        provider = self.settings.stt_provider.strip().lower()
        if provider not in {"gemini", "openai", "groq"}:
            return ""
        return (secrets.get_secret(secrets.stt_secret_name(provider)) or
                secrets.get_secret(secrets.provider_secret_name(provider)))

    def ready(self) -> bool:
        """Configuration readiness, not a live network/model-access test."""
        try:
            self.base_url()
            return bool(self.settings.text_model.strip() and (self.provider == "ollama" or self.api_key()))
        except ProviderError:
            return False

    def stt_ready(self) -> bool:
        provider = self.settings.stt_provider.strip().lower()
        if not self.settings.stt_model.strip():
            return False
        if provider == "local":
            try:
                return importlib.util.find_spec("faster_whisper") is not None
            except (ImportError, ValueError):
                return False
        return provider in {"gemini", "openai", "groq"} and bool(self.stt_key())

    def vision_ready(self) -> bool:
        """Configured opt-in only; the chosen model must actually support images."""
        return self.ready() and self.settings.vision_enabled

    def _options(self) -> dict:
        return {"base_url": self.base_url(), "provider": self.name,
                "native_anthropic": self.provider == "anthropic",
                "key_required": self.provider != "ollama"}

    def generate(self, api_key: str | None, model: str, history: list[dict], *,
                 system: str = gemini_text.SYSTEM_PROMPT, json_mode: bool = False,
                 cancel: threading.Event | None = None, client: httpx.Client | None = None,
                 sleep: Callable[[float], None] | None = None,
                 on_retry: Callable[[int, ProviderError], None] | None = None) -> str:
        self.base_url()  # reject unsupported providers before fetching/sending secrets
        key = self.api_key() if api_key is None else api_key
        kwargs = {"system": system, "json_mode": json_mode, "cancel": cancel,
                  "client": client, "sleep": sleep, "on_retry": on_retry}
        if self.provider == "gemini":
            return gemini_text.generate(key, model, history, **kwargs)
        if self.provider == "ollama" and client is None:
            from . import ollama
            return ollama.chat(self.base_url(), model, history, system=system, json_mode=json_mode, cancel=cancel)
        return compatible.generate(key, model, history, **self._options(), **kwargs)

    def web_answer(self, api_key: str | None, model: str, question: str, *, system: str = "",
                   cancel: threading.Event | None = None) -> str:
        """Answer from live web search. Only Gemini offers grounding here; others return ''."""
        if self.provider != "gemini":
            return ""
        key = self.api_key() if api_key is None else api_key
        return gemini_text.generate(key, model, [{"role": "user", "text": question}],
                                    system=system or gemini_text.SYSTEM_PROMPT, grounded=True, cancel=cancel)

    def generate_with_image(self, api_key: str | None, model: str, prompt: str, jpeg_bytes: bytes, *,
                            system: str | None = None, json_mode: bool = False,
                            cancel: threading.Event | None = None, client: httpx.Client | None = None,
                            sleep: Callable[[float], None] | None = None,
                            on_retry: Callable[[int, ProviderError], None] | None = None) -> str:
        if not self.settings.vision_enabled:
            raise CapabilityError("Vision is disabled in Settings. Enable it only for a model that supports images.")
        if not jpeg_bytes:
            raise errors.BadRequest("No image was supplied.")
        if self.provider == "groq" and any(tag in model.casefold() for tag in ("gpt-oss", "llama-3")):
            raise CapabilityError("The selected Groq model is text-only and cannot inspect screenshots. "
                                  "Choose a Groq vision model in Settings, or use OpenAI/Claude for PC screen control.")
        self.base_url()
        key = self.api_key() if api_key is None else api_key
        kwargs = {"system": system, "json_mode": json_mode, "cancel": cancel,
                  "client": client, "sleep": sleep, "on_retry": on_retry}
        if self.provider == "gemini":
            return gemini_text.generate_with_image(key, model, prompt, jpeg_bytes, **kwargs)
        return compatible.generate_with_image(key, model, prompt, jpeg_bytes, **self._options(), **kwargs)

    def transcribe_wav(self, api_key: str | None, model: str | None, wav_bytes: bytes, *,
                       cancel: threading.Event | None = None, client: httpx.Client | None = None,
                       sleep: Callable[[float], None] | None = None,
                       on_retry: Callable[[int, ProviderError], None] | None = None) -> str:
        """Independent STT. Legacy positional key/model are accepted, NEVER used."""
        if not wav_bytes:
            raise errors.BadRequest("No audio was captured.")
        if cancel and cancel.is_set():
            raise errors.Cancelled("Cancelled.")
        provider = self.settings.stt_provider.strip().lower()
        stt_model = self.settings.stt_model.strip()
        if not stt_model:
            raise errors.BadRequest("No speech-recognition model selected in Settings.")
        if provider == "local":
            return self._transcribe_local(stt_model, wav_bytes, cancel)
        if provider not in {"gemini", "openai", "groq"}:
            raise CapabilityError("Unsupported speech provider. Select Gemini, OpenAI, Groq or local faster-whisper; "
                                  "chat-provider audio support is not assumed.")
        try:
            return self._transcribe_with(provider, stt_model, self.stt_key(), wav_bytes,
                                         cancel=cancel, client=client, sleep=sleep, on_retry=on_retry)
        except (errors.RateLimited, errors.RequestTimeout, errors.NetworkFailure, errors.Overloaded) as first:
            # The chosen speech service is busy or out of quota (e.g. Gemini's free tier): try another
            # speech service the user already has a key for, so talking keeps working.
            for other in ("groq", "openai", "gemini"):
                if other == provider or client is not None:
                    continue
                key = self._stt_key_for(other)
                if not key:
                    continue
                try:
                    text = self._transcribe_with(other, config.STT_MODEL_DEFAULTS[other], key, wav_bytes,
                                                 cancel=cancel, sleep=sleep)
                    self.last_stt_fallback = other
                    return text
                except errors.Cancelled:
                    raise
                except ProviderError:
                    continue
            raise first

    last_stt_fallback = ""

    def _stt_key_for(self, provider: str) -> str:
        return (secrets.get_secret(secrets.stt_secret_name(provider)) or
                secrets.get_secret(secrets.provider_secret_name(provider)))

    def _transcribe_with(self, provider: str, stt_model: str, key: str, wav_bytes: bytes, *, cancel=None,
                         client=None, sleep=None, on_retry=None) -> str:
        if provider == "gemini":
            return gemini_text.transcribe_wav(key, stt_model, wav_bytes, cancel=cancel, client=client)
        return compatible.transcribe_wav(key, stt_model, wav_bytes,
                                        base_url=config.PROVIDER_BASE_URLS[provider],
                                        provider=config.STT_PROVIDERS[provider], cancel=cancel, client=client,
                                        sleep=sleep, on_retry=on_retry, language=self._speech_language())

    def _speech_language(self) -> str:
        """The Language setting doubles as a speech hint; "auto" lets the provider detect it."""
        lang = getattr(self.settings, "response_language", "auto")
        return lang if lang in ("en", "zh", "hi", "es", "fr") else ""

    def _transcribe_local(self, model: str, wav_bytes: bytes, cancel: threading.Event | None) -> str:
        try:
            # No import or model download at startup. First use may download model weights.
            from faster_whisper import WhisperModel
        except ImportError:
            raise CapabilityError("Local speech recognition needs the optional faster-whisper package. "
                                  "Install it or choose Gemini, OpenAI or Groq in Settings.") from None
        try:
            # Serialize lazy loading and use of this CPU model; cache only selected model.
            with self._whisper_lock:
                if cancel and cancel.is_set():
                    raise errors.Cancelled("Cancelled.")
                if self._whisper is None or self._whisper_model != model:
                    self._whisper = WhisperModel(model, device="cpu", compute_type="int8")
                    self._whisper_model = model
                if cancel and cancel.is_set():
                    raise errors.Cancelled("Cancelled.")
                segments, _ = self._whisper.transcribe(
                    io.BytesIO(wav_bytes), language=self._speech_language() or None, vad_filter=True,
                    condition_on_previous_text=False,
                    initial_prompt="Jarvis, open YouTube. What time is it? Open WhatsApp and GitHub.",
                )
                parts = []
                for segment in segments:
                    if cancel and cancel.is_set():
                        raise errors.Cancelled("Cancelled.")
                    parts.append(segment.text.strip())
                return " ".join(part for part in parts if part)
        except ProviderError:
            raise
        except Exception:
            raise ProviderError("Local speech recognition failed. Check the multilingual model name/path, "
                                "available memory, and first-use model download connection.") from None
