"""Secure per-user secret storage via OS keyring (Windows Credential Manager).

Secrets are never stored in settings.json, logged, or returned in error messages.
"""
from __future__ import annotations

import hashlib
import os

from .config import APP_NAME, ENV_FISH_KEY, ENV_GEMINI_KEY

GEMINI = "gemini_api_key"
FISH = "fish_api_key"
OPENAI = "openai_api_key"
XAI = "xai_api_key"
GROQ = "groq_api_key"
ANTHROPIC = "anthropic_api_key"
OPENROUTER = "openrouter_api_key"
CEREBRAS = "cerebras_api_key"
OLLAMA = "ollama_api_key"
CUSTOM = "custom_api_key"
EMAIL_PASSWORD = "imap_password"
_PROVIDER_NAMES = {"gemini": GEMINI, "openai": OPENAI, "xai": XAI, "groq": GROQ,
                   "anthropic": ANTHROPIC, "openrouter": OPENROUTER, "cerebras": CEREBRAS, "ollama": OLLAMA,
                   "custom": CUSTOM}
_ENV = {GEMINI: ENV_GEMINI_KEY, FISH: ENV_FISH_KEY, EMAIL_PASSWORD: "JARVIS_IMAP_PASSWORD"}
_ENV.update({name: f"JARVIS_{provider.upper()}_API_KEY"
             for provider, name in _PROVIDER_NAMES.items() if provider != "custom"})
_ENV.update({f"{provider}_stt_api_key": f"JARVIS_{provider.upper()}_STT_API_KEY"
             for provider in ("gemini", "openai", "groq")})


class SecretStoreError(Exception):
    pass


def provider_secret_name(provider: str, base_url: str = "") -> str:
    """Custom and remote Ollama secrets are endpoint-scoped to avoid key leakage."""
    if provider not in _PROVIDER_NAMES:
        raise SecretStoreError("Unknown API provider.")
    name = _PROVIDER_NAMES[provider]
    if provider in {"custom", "ollama"}:
        endpoint = base_url.strip().rstrip("/")
        digest = hashlib.sha256(endpoint.encode("utf-8")).hexdigest()[:24]
        return f"{name}:{digest}"
    return name


def stt_secret_name(provider: str) -> str:
    if provider not in {"gemini", "openai", "groq"}:
        raise SecretStoreError("This speech provider does not use an API key.")
    return f"{provider}_stt_api_key"


def env_name(name: str) -> str:
    return _ENV.get(name, "")


def _kr():
    try:
        import keyring
        return keyring
    except Exception as exc:  # pragma: no cover
        raise SecretStoreError("Secure storage is unavailable (keyring not installed).") from exc


def get_secret(name: str) -> str:
    """Return secret or ''; provider-specific env overrides are for development."""
    env = os.environ.get(_ENV.get(name, ""), "").strip()
    if env:
        return env
    try:
        return (_kr().get_password(APP_NAME, name) or "").strip()
    except Exception:
        return ""


def set_secret(name: str, value: str) -> None:
    """Save then read back to verify; never claim success if verification failed."""
    value = value.strip()
    if not value:
        raise SecretStoreError("The key is empty.")
    kr = _kr()
    try:
        kr.set_password(APP_NAME, name, value)
        stored = kr.get_password(APP_NAME, name)
    except Exception as exc:
        raise SecretStoreError("Windows secure storage refused to save the key.") from exc
    if stored != value:
        raise SecretStoreError("The key could not be verified after saving. It was NOT saved.")


def delete_secret(name: str) -> None:
    try:
        _kr().delete_password(APP_NAME, name)
    except Exception:
        pass


def has_secret(name: str) -> bool:
    return bool(get_secret(name))
