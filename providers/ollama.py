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


# ---------------------------------------------------------------- chat (native API)
# Native /api/chat instead of the OpenAI-compatible endpoint, because only the native API lets
# JARVIS set the context size (the default 4096 is smaller than JARVIS's instructions plus a
# conversation), turn off "thinking" (which can use the whole answer budget), cap the answer
# length, and stream, so a request can be stopped at once.
NUM_CTX = 8192
NUM_PREDICT = 1024
HISTORY_TURNS = 10            # messages kept for the local model
CHAT_TIMEOUT_S = 90.0         # whole request, including model load


def _native_base(base_url: str) -> str:
    endpoint = validate_local_endpoint(base_url or "http://127.0.0.1:11434").rstrip("/")
    if endpoint.casefold().endswith("/v1"):
        endpoint = endpoint[:-3]
    # "localhost" can try IPv6 first on Windows; Ollama listens on IPv4.
    return endpoint.replace("://localhost", "://127.0.0.1", 1)


def chat(base_url: str, model: str, history: list[dict], *, system: str | None = None, json_mode: bool = False,
         cancel=None, client: httpx.Client | None = None, timeout: float = CHAT_TIMEOUT_S) -> str:
    import json
    import time
    if not model.strip():
        raise errors.BadRequest("No local model selected. Choose one in Settings.")
    messages = []
    for item in history[-HISTORY_TURNS:]:
        role = "assistant" if item.get("role") in {"model", "assistant"} else "user"
        text = item.get("text", item.get("content", ""))
        if isinstance(text, str) and text:
            messages.append({"role": role, "content": text})
    if not messages:
        raise errors.BadRequest("The conversation is empty.")
    if system:
        messages.insert(0, {"role": "system", "content": system + (
            "\nReturn only a valid JSON object, with no Markdown fences or commentary." if json_mode else "")})
    body = {"model": model.strip(), "messages": messages, "stream": True, "think": False, "keep_alive": "30m",
            "options": {"num_ctx": NUM_CTX, "num_predict": NUM_PREDICT}}
    if json_mode:
        body["format"] = "json"
    url = _native_base(base_url) + "/api/chat"
    deadline = time.monotonic() + timeout
    own = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0), follow_redirects=False)
    parts: list[str] = []
    try:
        try:
            with client.stream("POST", url, json=body) as response:
                if response.status_code == 404:
                    raise OllamaError(f"The local model '{model}' is not installed. Download it in Settings or pick another.")
                if not 200 <= response.status_code < 300:
                    response.read()
                    try:
                        detail = str(response.json().get("error", ""))[:200]
                    except ValueError:
                        detail = ""
                    if "think" in detail.casefold():   # older Ollama or a model without thinking support
                        body.pop("think", None)
                        return chat(base_url, model, history, system=system, json_mode=json_mode,
                                    cancel=cancel, timeout=max(5.0, deadline - time.monotonic()))
                    raise OllamaError(f"Ollama could not answer (HTTP {response.status_code}). {detail}".strip())
                for line in response.iter_lines():
                    if cancel is not None and cancel.is_set():
                        raise errors.Cancelled("Cancelled.")
                    if time.monotonic() > deadline:
                        raise errors.RequestTimeout("The local model took too long to answer.")
                    if not line.strip():
                        continue
                    chunk = json.loads(line)
                    if chunk.get("error"):
                        raise OllamaError(f"Ollama error: {str(chunk['error'])[:200]}")
                    parts.append((chunk.get("message") or {}).get("content", ""))
                    if chunk.get("done"):
                        break
        except httpx.TimeoutException:
            raise errors.RequestTimeout("The local model took too long to answer.") from None
        except httpx.TransportError:
            raise OllamaError("Ollama isn't running. Start Ollama (or restart JARVIS) and try again.") from None
        except ValueError:
            raise OllamaError("Ollama returned an unreadable reply.") from None
    finally:
        if own:
            client.close()
    text = "".join(parts).strip()
    if not text:
        raise OllamaError("The local model returned an empty reply. Try again.")
    return text
