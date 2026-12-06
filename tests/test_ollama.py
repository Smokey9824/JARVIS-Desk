import httpx
import pytest

from jarvis import config
from jarvis.providers import errors, ollama


@pytest.fixture
def app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_list_models_native_tags_with_mock_transport():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"models": [{"name": "llama3.2:latest"}, {"name": "qwen3:8b"}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert ollama.list_models("http://localhost:11434", client=client) == ["llama3.2:latest", "qwen3:8b"]
    assert str(seen[0].url) == "http://localhost:11434/api/tags"


def test_list_models_openai_compatible_shape_with_mock_transport():
    def handler(request):
        assert str(request.url) == "http://127.0.0.1:11434/v1/models"
        return httpx.Response(200, json={"data": [{"id": "qwen3:8b"}, {"id": "llama3.2:latest"}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        assert ollama.list_models("http://127.0.0.1:11434/v1", client=client) == ["llama3.2:latest", "qwen3:8b"]


@pytest.mark.parametrize("endpoint", [
    "http://remote.example:11434",
    "https://api.example/v1",
    "http://192.168.1.10:11434",
    "https://user:pass@localhost:11434",
])
def test_local_endpoint_rejects_non_loopback_or_credentials(endpoint):
    with pytest.raises(errors.BadRequest, match="localhost or loopback"):
        ollama.list_models(endpoint)


def test_ui_refresh_fills_editable_combo_without_network(monkeypatch, app):
    from jarvis.ui import settings_dialog
    from jarvis.ui.settings_dialog import SettingsDialog

    settings = config.Settings(chat_provider="ollama", text_model="missing:custom")
    dialog = SettingsDialog(settings)
    calls = []

    def fake_list_models(endpoint):
        calls.append(endpoint)
        return ["llama3.2:latest", "qwen3:8b"]

    class ImmediateThread:
        def __init__(self, target, daemon):
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(settings_dialog.ollama, "list_models", fake_list_models)
    monkeypatch.setattr(settings_dialog.threading, "Thread", ImmediateThread)
    dialog.refresh_ollama_models()

    assert calls == ["http://localhost:11434/v1"]
    assert [dialog.text_model.itemText(i) for i in range(dialog.text_model.count())] == ["llama3.2:latest", "qwen3:8b"]
    assert dialog.text_model.currentText() == "llama3.2:latest"
    assert "Found 2 local Ollama model" in dialog.status.text()
    assert "Vision support is not inferred" in dialog.status.text()
    dialog.close()
