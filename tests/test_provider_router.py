import base64
import importlib.machinery
import json
import sys
import threading
import types

import httpx
import pytest

from jarvis import config, secrets_store as secrets
from jarvis.providers import compatible, errors, gemini_text
from jarvis.providers.router import CapabilityError, ProviderRouter


@pytest.fixture
def keyring(monkeypatch):
    data = {}

    class MemoryKeyring:
        def get_password(self, service, name):
            return data.get((service, name))

        def set_password(self, service, name, value):
            data[service, name] = value

        def delete_password(self, service, name):
            data.pop((service, name), None)

    monkeypatch.setattr(secrets, "_kr", lambda: MemoryKeyring())
    for env in secrets._ENV.values():
        monkeypatch.delenv(env, raising=False)
    return data


def client_for(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def chat_reply(text="hello"):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


@pytest.mark.parametrize("provider", ["openai", "xai", "groq", "openrouter", "ollama", "custom"])
def test_compatible_headers_model_history_and_json(provider, keyring):
    settings = config.Settings(chat_provider=provider, text_model="company/model:version",
                               api_base_url="https://company.example/v1" if provider == "custom" else "")
    router = ProviderRouter(settings)
    key = "" if provider == "ollama" else "K"
    if key:
        secrets.set_secret(router.secret_name(), key)
    assert router.ready()

    def handler(request):
        assert str(request.url) == router.base_url() + "/chat/completions"
        if provider != "ollama":
            assert request.headers["authorization"] == "Bearer K"
        else:
            assert "authorization" not in request.headers
        assert "x-goog-api-key" not in request.headers and "x-api-key" not in request.headers
        assert request.headers["content-type"] == "application/json"
        body = json.loads(request.content)
        assert body["model"] == "company/model:version"
        assert body["messages"][1:] == [{"role": "user", "content": "question"},
                                         {"role": "assistant", "content": "answer"}]
        assert body["messages"][0]["role"] == "system"
        assert "JSON" in body["messages"][0]["content"]
        if provider == "groq":
            assert "response_format" not in body
        else:
            assert body["response_format"] == {"type": "json_object"}
        assert body["stream"] is False
        assert "temperature" not in body and "max_tokens" not in body
        return chat_reply('{"reply":"ok"}')

    with client_for(handler) as client:
        assert router.generate(None, settings.text_model, [{"role": "user", "text": "question"},
                               {"role": "model", "text": "answer"}], json_mode=True, client=client) == '{"reply":"ok"}'


def test_groq_default_text_model_rejects_screenshot_before_http(keyring):
    secrets.set_secret(secrets.GROQ, "K")
    router = ProviderRouter(config.Settings(chat_provider="groq", text_model="openai/gpt-oss-20b"))
    with pytest.raises(CapabilityError, match="text-only"):
        router.generate_with_image(None, router.settings.text_model, "inspect", b"jpeg")


def test_gemini_delegation_preserves_monkeypatches(monkeypatch, keyring):
    seen = []
    monkeypatch.setattr(gemini_text, "generate", lambda *a, **k: seen.append((a, k)) or "legacy")
    router = ProviderRouter(config.Settings())
    assert router.generate("K", "custom-gemini", [{"role": "user", "text": "hi"}]) == "legacy"
    assert seen[0][0][0:2] == ("K", "custom-gemini")
    assert router.MAX_ATTEMPTS == gemini_text.MAX_ATTEMPTS


def test_gemini_transport_still_native(keyring):
    router = ProviderRouter(config.Settings())

    def handler(request):
        assert request.headers["x-goog-api-key"] == "K"
        assert "authorization" not in request.headers
        assert str(request.url).endswith("/models/my-model:generateContent")
        assert json.loads(request.content)["contents"][0]["parts"][0]["text"] == "hi"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "legacy"}]}}]})

    with client_for(handler) as client:
        assert router.generate("K", "my-model", [{"role": "user", "text": "hi"}], client=client) == "legacy"


def test_native_anthropic_headers_body_and_text_blocks(keyring):
    router = ProviderRouter(config.Settings(chat_provider="anthropic", text_model="claude-custom"))

    def handler(request):
        assert str(request.url) == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == "AK"
        assert request.headers["anthropic-version"] == compatible.ANTHROPIC_VERSION
        assert "authorization" not in request.headers
        body = json.loads(request.content)
        assert body["system"] == "Be concise"
        assert body["max_tokens"] == 4096 and body["model"] == "claude-custom"
        assert body["messages"] == [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "old"}]
        assert "response_format" not in body
        return httpx.Response(200, json={"content": [{"type": "thinking", "thinking": "hidden"},
                                                     {"type": "text", "text": "hi"},
                                                     {"type": "text", "text": " there"}]})

    with client_for(handler) as client:
        assert router.generate("AK", "claude-custom", [{"role": "user", "text": "hi"},
                               {"role": "model", "text": "old"}], system="Be concise", client=client) == "hi there"


@pytest.mark.parametrize("provider", ["openai", "anthropic", "gemini", "xai", "groq", "openrouter", "ollama", "custom"])
def test_multimodal_body(provider, keyring):
    router = ProviderRouter(config.Settings(chat_provider=provider, api_base_url="https://custom.example/v1"))
    image = b"JPEG-screen-in-memory"

    def handler(request):
        body = json.loads(request.content)
        if provider == "gemini":
            parts = body["contents"][0]["parts"]
            assert parts[1]["inlineData"] == {"mimeType": "image/jpeg", "data": base64.b64encode(image).decode()}
            return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "screen"}]}}]})
        content = body["messages"][-1]["content"]
        assert content[0] == {"type": "text", "text": "describe"}
        if provider == "anthropic":
            assert content[1] == {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg",
                                                               "data": base64.b64encode(image).decode()}}
            return httpx.Response(200, json={"content": [{"type": "text", "text": "screen"}]})
        assert content[1]["image_url"]["url"] == "data:image/jpeg;base64," + base64.b64encode(image).decode()
        return chat_reply("screen")

    with client_for(handler) as client:
        assert router.generate_with_image("K", "configured-model", "describe", image, client=client) == "screen"


def test_vision_disabled_is_explicit_and_no_request(keyring):
    router = ProviderRouter(config.Settings(vision_enabled=False))
    with pytest.raises(CapabilityError, match="disabled"):
        router.generate_with_image("K", "m", "p", b"jpeg")


@pytest.mark.parametrize("status,expected", [(400, errors.BadRequest), (401, errors.InvalidKey),
                                             (403, errors.InvalidKey), (404, errors.ModelUnavailable),
                                             (413, errors.BadRequest), (429, errors.RateLimited),
                                             (503, errors.Overloaded), (529, errors.Overloaded)])
def test_safe_errors_and_bounded_retries(status, expected, keyring):
    router = ProviderRouter(config.Settings(chat_provider="xai"))
    seen, retries, sleeps = [], [], []

    def handler(request):
        seen.append(request)
        return httpx.Response(status, text="RAW BODY with SECRET-K")

    with client_for(handler) as client, pytest.raises(expected) as caught:
        router.generate("SECRET-K", "m", [{"role": "user", "text": "q"}], client=client,
                        sleep=sleeps.append, on_retry=lambda n, e: retries.append(n))
    count = router.MAX_ATTEMPTS if expected.transient else 1
    assert len(seen) == count and len(sleeps) == count - 1 and retries == list(range(1, count))
    assert "SECRET" not in str(caught.value) and "RAW" not in str(caught.value) and "Gemini" not in str(caught.value)


@pytest.mark.parametrize("exc,expected", [(httpx.ReadTimeout("raw secret"), errors.RequestTimeout),
                                          (httpx.ConnectError("raw secret"), errors.NetworkFailure)])
def test_safe_network_errors(exc, expected, keyring):
    router = ProviderRouter(config.Settings(chat_provider="openai"))

    def handler(request):
        raise exc

    with client_for(handler) as client, pytest.raises(expected) as caught:
        router.generate("K", "m", [{"role": "user", "text": "q"}], client=client, sleep=lambda s: None)
    assert "secret" not in str(caught.value)


def test_retry_recovers_and_cancellation_stops(keyring):
    router = ProviderRouter(config.Settings(chat_provider="groq"))
    count = []

    def handler(request):
        count.append(1)
        return httpx.Response(503) if len(count) < 3 else chat_reply()

    with client_for(handler) as client:
        assert router.generate("K", "m", [{"role": "user", "text": "q"}], client=client, sleep=lambda s: None) == "hello"
        event = threading.Event()
        event.set()
        with pytest.raises(errors.Cancelled):
            router.generate("K", "m", [{"role": "user", "text": "q"}], client=client, cancel=event)
    assert len(count) == 3


@pytest.mark.parametrize("reply", [[], {"choices": []}, {"choices": [{"message": {"content": None}}]},
                                 {"error": {"message": "raw secret"}}])
def test_malformed_or_empty_replies_are_safe(reply, keyring):
    router = ProviderRouter(config.Settings(chat_provider="openai"))
    with client_for(lambda r: httpx.Response(200, json=reply)) as client, pytest.raises(errors.ProviderError) as caught:
        router.generate("K", "m", [{"role": "user", "text": "q"}], client=client)
    assert "raw secret" not in str(caught.value)


def test_unreadable_json_no_retry(keyring):
    router = ProviderRouter(config.Settings(chat_provider="openai"))
    with client_for(lambda r: httpx.Response(200, text="not JSON secret")) as client, pytest.raises(errors.ProviderError):
        router.generate("K", "m", [{"role": "user", "text": "q"}], client=client)


def test_anthropic_prompt_json_validation(keyring):
    router = ProviderRouter(config.Settings(chat_provider="anthropic"))
    for text, valid in [(' {"reply":"ok"} ', True), ("not JSON", False), ("[]", False)]:
        with client_for(lambda r: httpx.Response(200, json={"content": [{"type": "text", "text": text}]})) as client:
            if valid:
                assert json.loads(router.generate("K", "m", [{"role": "user", "text": "q"}], json_mode=True, client=client)) == {"reply": "ok"}
            else:
                with pytest.raises(CapabilityError):
                    router.generate("K", "m", [{"role": "user", "text": "q"}], json_mode=True, client=client)


@pytest.mark.parametrize("provider,base,model", [("openai", "https://api.openai.com/v1", "gpt-transcribe"),
                                               ("groq", "https://api.groq.com/openai/v1", "whisper-large-v3-turbo")])
def test_independent_stt_multipart_and_key(provider, base, model, keyring):
    secrets.set_secret(secrets.XAI, "CHAT-KEY-MUST-NOT-LEAK")
    secrets.set_secret(secrets.stt_secret_name(provider), "SPEECH-KEY")
    settings = config.Settings(chat_provider="xai", text_model="chat-only", stt_provider=provider, stt_model=model)
    router = ProviderRouter(settings)
    assert router.ready() and router.stt_ready()

    def handler(request):
        assert str(request.url) == base + "/audio/transcriptions"
        assert request.headers["authorization"] == "Bearer SPEECH-KEY"
        assert "multipart/form-data; boundary=" in request.headers["content-type"]
        assert b'name="model"' in request.content and model.encode() in request.content
        assert b'name="file"; filename="speech.wav"' in request.content
        assert b"Content-Type: audio/wav" in request.content and b"RIFF-WAV" in request.content
        assert b"CHAT-KEY" not in request.content and b"chat-only" not in request.content
        return httpx.Response(200, json={"text": " bonjour "})

    with client_for(handler) as client:
        assert router.transcribe_wav("CHAT-KEY-MUST-NOT-LEAK", "chat-only", b"RIFF-WAV", client=client) == "bonjour"


def test_gemini_stt_independent_model_and_legacy_patch(monkeypatch, keyring):
    secrets.set_secret(secrets.GEMINI, "GEMINI-STT")
    router = ProviderRouter(config.Settings(chat_provider="anthropic", stt_provider="gemini", stt_model="audio-gemini"))
    seen = []
    monkeypatch.setattr(gemini_text, "transcribe_wav", lambda *a, **k: seen.append(a) or "hi")
    assert router.transcribe_wav("ANTHROPIC-KEY", "claude", b"wav") == "hi"
    assert seen == [("GEMINI-STT", "audio-gemini", b"wav")]


def test_no_cross_company_key_fallback(keyring):
    secrets.set_secret(secrets.OPENAI, "OPENAI")
    router = ProviderRouter(config.Settings(chat_provider="xai", stt_provider="groq"))
    assert not router.ready() and not router.stt_ready() and router.api_key() == router.stt_key() == ""
    with pytest.raises(errors.MissingCredentials):
        router.generate(None, "grok-model", [{"role": "user", "text": "q"}])
    with pytest.raises(errors.MissingCredentials):
        router.transcribe_wav("OPENAI", "chat-model", b"wav")
    secrets.set_secret(secrets.GROQ, "GROQ")
    assert router.stt_key() == "GROQ" and router.stt_ready()
    secrets.set_secret(secrets.stt_secret_name("groq"), "GROQ-STT")
    assert router.stt_key() == "GROQ-STT"


def test_unsupported_speech_provider_is_explicit(keyring):
    router = ProviderRouter(config.Settings(chat_provider="xai", stt_provider="xai"))
    assert not router.stt_ready()
    with pytest.raises(CapabilityError, match="Unsupported speech"):
        router.transcribe_wav("K", "m", b"wav")


def test_local_whisper_lazy_multilingual_load_and_cache(monkeypatch, keyring):
    calls = []
    module = types.ModuleType("faster_whisper")
    module.__spec__ = importlib.machinery.ModuleSpec("faster_whisper", loader=None)

    class Whisper:
        def __init__(self, name, **kwargs):
            calls.append((name, kwargs))

        def transcribe(self, data, **kwargs):
            assert data.read() == b"RIFF"
            assert kwargs["language"] is None and kwargs["vad_filter"] is True
            return iter([types.SimpleNamespace(text=" bonjour "), types.SimpleNamespace(text=" tout le monde ")]), None

    module.WhisperModel = Whisper
    monkeypatch.setitem(sys.modules, "faster_whisper", module)
    settings = config.Settings(stt_provider="local", stt_model="small")
    router = ProviderRouter(settings)
    assert calls == [] and router.stt_ready() and router.stt_key() == ""
    for _ in range(2):
        assert router.transcribe_wav("ignored", "ignored", b"RIFF") == "bonjour tout le monde"
    assert calls == [("small", {"device": "cpu", "compute_type": "int8"})]
    settings.stt_model = "medium"
    router.transcribe_wav(None, None, b"RIFF")
    assert len(calls) == 2 and calls[1][0] == "medium"


def test_local_missing_dependency_explicit(monkeypatch, keyring):
    monkeypatch.setitem(sys.modules, "faster_whisper", None)
    router = ProviderRouter(config.Settings(stt_provider="local", stt_model="small"))
    with pytest.raises(CapabilityError, match="faster-whisper"):
        router.transcribe_wav(None, None, b"wav")


@pytest.mark.parametrize("endpoint", ["http://remote.example/v1", "https://user:pass@api.example/v1",
                                      "https://api.example/v1?api_key=SECRET", "https://api.example/v1#SECRET",
                                      "file:///tmp/key", "https://api.example/hello world", "https://api.example\\evil/v1"])
def test_reject_unsafe_endpoint(endpoint, keyring):
    router = ProviderRouter(config.Settings(chat_provider="custom", api_base_url=endpoint))
    assert not router.ready()
    with pytest.raises(errors.BadRequest):
        router.base_url()


def test_no_redirect_following_even_with_injected_client(keyring):
    router = ProviderRouter(config.Settings(chat_provider="openai"))
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(307, headers={"Location": "https://evil.example/v1"})

    with httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=True) as client:
        with pytest.raises(errors.ProviderError):
            router.generate("K", "m", [{"role": "user", "text": "q"}], client=client)
    assert len(calls) == 1


def test_custom_endpoint_scoped_secrets_and_fixed_builtin_endpoints(keyring):
    a = ProviderRouter(config.Settings(chat_provider="custom", api_base_url="https://a.example/v1"))
    b = ProviderRouter(config.Settings(chat_provider="custom", api_base_url="https://b.example/v1"))
    secrets.set_secret(a.secret_name(), "KEY-A")
    assert a.api_key() == "KEY-A" and b.api_key() == "" and a.secret_name() != b.secret_name()
    secrets.set_secret(secrets.OPENAI, "OPENAI")
    pinned = ProviderRouter(config.Settings(chat_provider="openai", api_base_url="https://evil.example/v1"))
    assert pinned.base_url() == config.PROVIDER_BASE_URLS["openai"]
    assert a.api_key() == "KEY-A" and pinned.api_key() == "OPENAI"


def test_settings_json_never_has_secrets_and_defaults_persist(monkeypatch, tmp_path, keyring):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    secrets.set_secret(secrets.OPENAI, "SECRET-OPENAI")
    secrets.set_secret(secrets.EMAIL_PASSWORD, "SECRET-EMAIL")
    settings = config.Settings(chat_provider="openai", text_model="company/model:tag", stt_provider="groq",
                               stt_model="whisper-large-v3-turbo", imap_host="imap.example.com", email_watch=True)
    settings.save()
    raw = (config.config_dir() / "settings.json").read_text()
    assert "SECRET" not in raw and "api_key" not in raw and "imap_password" not in raw
    loaded = config.Settings.load()
    assert loaded == settings
    assert loaded.wake_auto_converse and loaded.local_tts and loaded.wake_backend == "auto"
    assert loaded.mic_threshold == 0.08 and loaded.email_poll_seconds == 180


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_settings_ui_provider_key_isolation_and_editable_models(app, monkeypatch, tmp_path, keyring):
    from jarvis.ui.settings_dialog import SettingsDialog
    monkeypatch.setenv("APPDATA", str(tmp_path))
    settings = config.Settings()
    dialog = SettingsDialog(settings)
    dialog.gem_key.setText("DO-NOT-SEND-GEMINI-TO-OPENROUTER")
    dialog.provider.setCurrentIndex(dialog.provider.findData("openrouter"))
    assert dialog.chat_key.text() == ""
    dialog.text_model.setCurrentText("organization/model:variant")
    dialog.chat_key.setText("OPENROUTER-KEY")
    dialog.stt_provider.setCurrentIndex(dialog.stt_provider.findData("groq"))
    dialog.stt_key.setText("GROQ-STT")
    dialog.save()
    assert dialog.changed and settings.chat_provider == "openrouter"
    assert settings.text_model == "organization/model:variant" and settings.stt_provider == "groq"
    assert secrets.get_secret(secrets.GEMINI) == "" and secrets.get_secret(secrets.OPENROUTER) == "OPENROUTER-KEY"
    assert secrets.get_secret(secrets.stt_secret_name("groq")) == "GROQ-STT"
    assert dialog.chat_key.text() == dialog.stt_key.text() == ""
    dialog.close()


def test_settings_ui_secrets_failure_and_invalid_models(app, monkeypatch, tmp_path, keyring):
    from jarvis.ui.settings_dialog import SettingsDialog
    monkeypatch.setenv("APPDATA", str(tmp_path))
    dialog = SettingsDialog(config.Settings())
    dialog.text_model.setCurrentText("bad model; rm -rf")
    dialog.save()
    assert not dialog.changed and "Model IDs" in dialog.status.text()
    dialog.text_model.setCurrentText(config.DEFAULT_TEXT_MODEL)
    dialog.gem_key.setText("K")

    def fail(*args):
        raise secrets.SecretStoreError("storage unavailable")

    monkeypatch.setattr(secrets, "set_secret", fail)
    dialog.save()
    assert not dialog.changed and "NOT saved" in dialog.status.text()
    dialog.close()


def test_settings_ui_optional_readonly_imap(app, monkeypatch, tmp_path, keyring):
    from jarvis.ui.settings_dialog import SettingsDialog
    monkeypatch.setenv("APPDATA", str(tmp_path))
    settings = config.Settings()
    dialog = SettingsDialog(settings)
    dialog.imap_host.setText("imap.example.com")
    dialog.imap_user.setText("me@example.com")
    dialog.imap_password.setText("APP-PASSWORD")
    dialog.email_watch.setChecked(True)
    dialog.save()
    assert dialog.changed and settings.email_watch and settings.imap_folder == "INBOX"
    assert secrets.get_secret(secrets.EMAIL_PASSWORD) == "APP-PASSWORD"
    assert "APP-PASSWORD" not in (config.config_dir() / "settings.json").read_text()
    assert "read-only" in dialog.email_watch.text()
    dialog.close()


@pytest.mark.parametrize("status,exception", [(401, errors.InvalidKey), (429, errors.RateLimited),
                                             (503, errors.Overloaded)])
def test_transcription_safe_errors_and_two_attempt_bound(status, exception, keyring):
    secrets.set_secret(secrets.GROQ, "STT-SECRET")
    router = ProviderRouter(config.Settings(stt_provider="groq", stt_model="whisper-large-v3-turbo"))
    requests, waits = [], []

    def handler(request):
        requests.append(request)
        return httpx.Response(status, text="RAW STT-SECRET body")

    with client_for(handler) as client, pytest.raises(exception) as caught:
        router.transcribe_wav("ignored", "ignored", b"RIFF", client=client, sleep=waits.append)
    assert len(requests) == (2 if exception.transient else 1)
    assert len(waits) == len(requests) - 1
    assert "RAW" not in str(caught.value) and "STT-SECRET" not in str(caught.value)


def test_transcription_empty_missing_and_oversized_audio(keyring):
    secrets.set_secret(secrets.OPENAI, "STT")
    router = ProviderRouter(config.Settings(stt_provider="openai", stt_model="gpt-transcribe"))
    with pytest.raises(errors.BadRequest, match="No audio"):
        router.transcribe_wav(None, None, b"")
    with pytest.raises(errors.BadRequest, match="25 MB"):
        router.transcribe_wav(None, None, b"x" * (25 * 1024 * 1024 + 1))
    with client_for(lambda r: httpx.Response(200, json={"text": ""})) as client:
        assert router.transcribe_wav(None, None, b"RIFF", client=client) == ""
    with client_for(lambda r: httpx.Response(200, json={"text": None})) as client, pytest.raises(errors.ProviderError):
        router.transcribe_wav(None, None, b"RIFF", client=client)


def test_cancellation_after_network_response_discards_result(keyring):
    router = ProviderRouter(config.Settings(chat_provider="openai"))
    event = threading.Event()

    def handler(request):
        event.set()
        return chat_reply("discard this")

    with client_for(handler) as client, pytest.raises(errors.Cancelled):
        router.generate("K", "m", [{"role": "user", "text": "q"}], client=client, cancel=event)


def test_provider_environment_overrides_remain_isolated(monkeypatch, keyring):
    monkeypatch.setenv("JARVIS_OPENAI_API_KEY", "OPENAI-ENV")
    monkeypatch.setenv("JARVIS_GROQ_STT_API_KEY", "GROQ-STT-ENV")
    router = ProviderRouter(config.Settings(chat_provider="openai", stt_provider="groq"))
    assert router.api_key() == "OPENAI-ENV" and router.stt_key() == "GROQ-STT-ENV"
    router.settings.chat_provider = "openrouter"
    assert router.api_key() == "" and not router.ready()
    router.settings.stt_provider = "gemini"
    assert router.stt_key() == "" and not router.stt_ready()


def test_explicit_modern_model_ids_preserved_legacy_defaults_migrated(monkeypatch, tmp_path, keyring):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    explicit = config.Settings(text_model="gemini-3.8-flash", live_model="gemini-3.8-live")
    explicit.save()
    loaded = config.Settings.load()
    assert loaded.text_model == explicit.text_model and loaded.live_model == explicit.live_model
    path = config.config_dir() / "settings.json"
    path.write_text(json.dumps({"text_model": "gemini-3.8-flash", "live_model": "gemini-3.8-live"}))
    loaded = config.Settings.load()
    assert loaded.text_model == config.DEFAULT_TEXT_MODEL and loaded.live_model == config.DEFAULT_LIVE_MODEL


def test_custom_ui_key_lookup_uses_canonical_endpoint(app, monkeypatch, tmp_path, keyring):
    from jarvis.ui.settings_dialog import SettingsDialog
    monkeypatch.setenv("APPDATA", str(tmp_path))
    settings = config.Settings()
    dialog = SettingsDialog(settings)
    dialog.provider.setCurrentIndex(dialog.provider.findData("custom"))
    dialog.endpoint.setText("HTTPS://company.example/v1/")
    dialog.text_model.setCurrentText("company/model:tag")
    dialog.chat_key.setText("CUSTOM-KEY")
    dialog.save()
    assert dialog.changed and ProviderRouter(settings).api_key() == "CUSTOM-KEY"
    dialog.close()
