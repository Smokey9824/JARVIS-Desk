"""Speech recognition never gets stuck on a busy/over-quota service, and local AI doesn't default to Gemini speech."""
import pytest

from jarvis import config
from jarvis.providers import errors
from jarvis.providers.router import ProviderRouter


def test_gemini_rate_limit_falls_back_to_groq(monkeypatch):
    router = ProviderRouter(config.Settings(chat_provider="ollama", stt_provider="gemini", stt_model="gemini-3.6-flash"))
    used = []

    def fake(provider, model, key, wav, **kw):
        used.append(provider)
        if provider == "gemini":
            raise errors.RateLimited("Gemini rate limit reached (429).")
        return "jarvis what time is it"

    monkeypatch.setattr(router, "_transcribe_with", fake)
    monkeypatch.setattr(router, "stt_key", lambda: "g-key")
    monkeypatch.setattr(router, "_stt_key_for", lambda p: "k" if p == "groq" else "")
    assert router.transcribe_wav(None, None, b"RIFF....") == "jarvis what time is it"
    assert used == ["gemini", "groq"] and router.last_stt_fallback == "groq"


def test_no_other_key_keeps_the_original_error(monkeypatch):
    router = ProviderRouter(config.Settings(stt_provider="gemini", stt_model="gemini-3.6-flash"))
    monkeypatch.setattr(router, "_transcribe_with", lambda *a, **k: (_ for _ in ()).throw(errors.RateLimited("429")))
    monkeypatch.setattr(router, "stt_key", lambda: "g")
    monkeypatch.setattr(router, "_stt_key_for", lambda p: "")
    with pytest.raises(errors.RateLimited):
        router.transcribe_wav(None, None, b"RIFF....")


def test_bad_key_is_not_hidden_by_fallback(monkeypatch):
    router = ProviderRouter(config.Settings(stt_provider="groq", stt_model="whisper-large-v3-turbo"))
    monkeypatch.setattr(router, "_transcribe_with", lambda *a, **k: (_ for _ in ()).throw(errors.InvalidKey("bad key")))
    monkeypatch.setattr(router, "stt_key", lambda: "x")
    monkeypatch.setattr(router, "_stt_key_for", lambda p: "k")
    with pytest.raises(errors.InvalidKey):
        router.transcribe_wav(None, None, b"RIFF....")


def test_wizard_local_ai_prefers_groq_over_gemini_speech(monkeypatch, tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from jarvis import secrets_store
    from jarvis.ui import setup_wizard
    monkeypatch.setattr(secrets_store, "has_secret", lambda name: name in {"gemini_api_key", "groq_api_key"})
    monkeypatch.setattr(setup_wizard.SetupWizard, "_start_mic_test", lambda self: None)
    w = setup_wizard.SetupWizard(config.Settings(stt_provider="gemini"))
    w.mode_local.setChecked(True)
    w._prepare_stt()
    assert w.stt.currentData() == "groq"


def test_language_setting_is_sent_as_a_speech_hint_and_prompt_has_no_thank_you():
    import httpx
    from jarvis.providers import compatible
    seen = []
    def handler(req):
        seen.append(req.content)
        return httpx.Response(200, json={"text": "what time is it"})
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        assert compatible.transcribe_wav("K", "whisper", b"RIFFmock", base_url="https://x/v1", provider="Groq",
                                         client=c, language="en") == "what time is it"
    body = seen[0]
    assert b'name="language"' in body and b"thank you" not in body.lower()
