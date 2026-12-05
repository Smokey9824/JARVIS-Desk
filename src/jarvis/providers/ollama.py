"""Safe local Ollama model discovery over HTTP; never invokes the Ollama CLI."""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

import httpx

from . import errors
from .compatible import validate_base_url


TIMEOUT_S = 5.0


class OllamaError(errors.ProviderError):
    """A safe, user-facing local Ollama discovery error."""


def validate_local_endpoint(base_url: str) -> str:
    """Validate and canonicalize an Ollama endpoint restricted to loopback hosts."""
    try:
        endpoint = validate_base_url(base_url)
        parsed = urlsplit(endpoint)
        hostname = (parsed.hostname or "").lower()
        is_loopback = hostname == "localhost"
        if not is_loopback:
            try:
                is_loopback = ipaddress.ip_address(hostname).is_loopback
            except ValueError:
                is_loopback = False
        if not is_loopback:
            raise ValueError
        return endpoint
    except (errors.ProviderError, ValueError):
        raise errors.BadRequest(
            "Ollama model detection is restricted to a localhost or loopback endpoint."
        ) from None


def _model_names(payload: object) -> list[str]:
    if not isinstance(payload, dict):
        return []
    # Ollama native GET /api/tags: {"models": [{"name": "qwen3:8b"}]}
    entries = payload.get("models")
    if not isinstance(entries, list):
        # OpenAI-compatible GET /v1/models: {"data": [{"id": "qwen3:8b"}]}
        entries = payload.get("data")
    if not isinstance(entries, list):
        return []
    names: list[str] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        value = entry.get("name") or entry.get("id")
        if isinstance(value, str) and value.strip() and value.strip() not in names:
            names.append(value.strip())
    return sorted(names, key=str.casefold)


def list_models(base_url: str, *, client: httpx.Client | None = None) -> list[str]:
    """Return installed model IDs from a local Ollama server.

    A base ending in ``/v1`` uses ``GET /v1/models``; other bases use the
    native ``GET /api/tags`` endpoint. The caller may inject an httpx client
    with MockTransport for tests. No request is made for an unsafe endpoint.
    """
    endpoint = validate_local_endpoint(base_url)
    parsed = urlsplit(endpoint)
    is_openai_path = parsed.path.rstrip("/").casefold().endswith("/v1")
    path = "/models" if is_openai_path else "/api/tags"
    url = endpoint.rstrip("/") + path
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)
    try:
        try:
            response = client.get(url, headers={"Accept": "application/json"}, follow_redirects=False)
        except httpx.TimeoutException:
            raise OllamaError("Local Ollama model detection timed out.") from None
        except httpx.TransportError:
            raise OllamaError("Ollama is unavailable. Start the local Ollama server and try again.") from None
        if not 200 <= response.status_code < 300:
            if response.status_code == 404:
                raise OllamaError("Ollama model-list endpoint was not found. Check the local base URL.")
            raise OllamaError(f"Ollama model detection failed (HTTP {response.status_code}).")
        try:
            payload = response.json()
        except ValueError:
            raise OllamaError("Ollama returned an unreadable model list.") from None
        models = _model_names(payload)
        if not models:
            raise OllamaError("Ollama is reachable, but it reports no installed models.")
        return models
    finally:
        if own:
            client.close()
