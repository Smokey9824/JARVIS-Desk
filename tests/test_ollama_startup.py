from jarvis.config import PROVIDER_MODEL_DEFAULTS
from jarvis.system import ollama_startup


def test_gemma_is_default_ollama_model():
    assert PROVIDER_MODEL_DEFAULTS["ollama"] == "gemma4:12b"
    assert ollama_startup.STARTUP_MODEL == "gemma4:12b"


def test_model_names_accept_ollama_tags_and_loaded_models():
    assert ollama_startup._model_names({"models": [{"name": "gemma4:12b"}, {"model": "llama3:8b"}]}) == {
        "gemma4:12b", "llama3:8b"
    }
    assert ollama_startup._model_names({"models": "invalid"}) == set()


def test_ready_model_is_not_pulled_or_generated(monkeypatch):
    requests = []

    def fake_request(path, payload=None, timeout=8.0):
        requests.append((path, payload))
        if path == "/api/tags":
            return {"models": [{"name": "gemma4:12b"}]}
        if path == "/api/ps":
            return {"models": [{"model": "gemma4:12b"}]}
        raise AssertionError(f"Unexpected Ollama request: {path}")

    monkeypatch.setattr(ollama_startup, "_request_json", fake_request)
    monkeypatch.setattr(ollama_startup, "_pull_model", lambda _model: (_ for _ in ()).throw(AssertionError("unexpected pull")))
    ollama_startup.ensure_ollama_model()
    assert requests == [("/api/tags", None), ("/api/ps", None)]


def test_missing_model_is_pulled_then_warmed(monkeypatch):
    requests = []
    pulled = []

    def fake_request(path, payload=None, timeout=8.0):
        requests.append((path, payload))
        if path == "/api/tags":
            return {"models": []}
        if path == "/api/ps":
            return {"models": []}
        if path == "/api/generate":
            return {"done": True}
        raise AssertionError(f"Unexpected Ollama request: {path}")

    monkeypatch.setattr(ollama_startup, "_request_json", fake_request)
    monkeypatch.setattr(ollama_startup, "_pull_model", pulled.append)
    ollama_startup.ensure_ollama_model()
    assert pulled == ["gemma4:12b"]
    assert requests[-1][0] == "/api/generate"
    assert requests[-1][1]["model"] == "gemma4:12b"
    assert requests[-1][1]["keep_alive"] == "30m"


def test_autostart_server_binds_to_loopback(monkeypatch):
    calls = []

    def fake_popen(args, **kwargs):
        calls.append((args, kwargs))

    monkeypatch.setattr(ollama_startup.subprocess, "Popen", fake_popen)
    ollama_startup._start_server("/path/to/ollama")
    assert calls[0][0] == ["/path/to/ollama", "serve"]
    assert calls[0][1]["env"]["OLLAMA_HOST"] == "127.0.0.1:11434"
