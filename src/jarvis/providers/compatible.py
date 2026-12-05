"""Blocking REST transports; no provider SDK dependency and no raw error bodies.

Chat Completions serves OpenAI/xAI/Groq/OpenRouter/Ollama/custom endpoints.
Anthropic uses native Messages, never a simulated OpenAI endpoint.
"""
from __future__ import annotations

import base64
import ipaddress
import threading
import time
from typing import Callable
from urllib.parse import urlsplit, urlunsplit

import httpx

from . import errors, gemini_text
from .errors import ProviderError

MAX_ATTEMPTS = gemini_text.MAX_ATTEMPTS
TIMEOUT_S = 60.0
ANTHROPIC_VERSION = "2026-10-21"


class CapabilityError(errors.BadRequest):
    kind = "capability"


def validate_base_url(base_url: str) -> str:
    """Allow HTTPS, or HTTP on loopback only. Forbid credentials/query in config."""
    try:
        p = urlsplit(base_url.strip())
        if p.scheme not in {"https", "http"} or not p.hostname or p.username or p.password:
            raise ValueError
        if p.query or p.fragment or p.port == 0:
            raise ValueError
        if any(c.isspace() or ord(c) < 32 for c in base_url) or "\\" in base_url:
            raise ValueError
        if p.scheme == "http":
            try:
                local = ipaddress.ip_address(p.hostname).is_loopback
            except ValueError:
                local = p.hostname.lower() == "localhost"
            if not local:
                raise ValueError
        return urlunsplit((p.scheme, p.netloc, p.path.rstrip("/"), "", ""))
    except ValueError:
        raise errors.BadRequest("API endpoint must be an HTTPS base URL (HTTP is allowed only on localhost). "
                                "Do not put credentials, query strings or fragments in the URL.") from None


def _status_error(status: int, provider: str, detail: str = "") -> ProviderError:
    if status in (401, 403):
        return errors.InvalidKey(f"{provider} rejected authentication ({status}). Check this provider's key in Settings.")
    if status == 404:
        return errors.ModelUnavailable(f"{provider} model or endpoint is unavailable (404). Check the model and base URL.")
    if status == 429:
        return errors.RateLimited(f"{provider} rate limit or quota reached (429). Wait or check your provider account.")
    if status in (400, 413, 415, 422):
        suffix = f" Details: {detail[:240]}" if detail else " Check model capabilities and settings."
        return errors.BadRequest(f"{provider} rejected the request ({status}).{suffix}")
    if status == 402:
        return errors.BadRequest(f"{provider} requires API credits or billing (402).")
    if 500 <= status < 600:
        return errors.Overloaded(f"{provider} is temporarily unavailable ({status}).")
    return ProviderError(f"{provider} returned an unexpected HTTP error ({status}).")


def _request(api_key: str, base_url: str, path: str, *, provider: str,
             native_anthropic: bool = False, key_required: bool = True,
             body: dict | None = None, form: dict | None = None, wav_bytes: bytes | None = None,
             cancel: threading.Event | None = None, client: httpx.Client | None = None,
             sleep: Callable[[float], None] | None = None,
             on_retry: Callable[[int, ProviderError], None] | None = None,
             attempts: int = MAX_ATTEMPTS) -> dict:
    endpoint = validate_base_url(base_url) + path
    if key_required and not api_key:
        raise errors.MissingCredentials(f"No {provider} API key. Open Settings and save this provider's key.")
    headers = {"Accept": "application/json"}
    if native_anthropic:
        headers.update({"x-api-key": api_key, "anthropic-version": ANTHROPIC_VERSION})
    elif api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    own = client is None
    client = client or httpx.Client(timeout=TIMEOUT_S, follow_redirects=False)
    wait = sleep or (lambda seconds: cancel.wait(seconds) if cancel else time.sleep(seconds))
    try:
        for attempt in range(attempts):
            if cancel and cancel.is_set():
                raise errors.Cancelled("Cancelled.")
            try:
                kwargs = {"json": body} if wav_bytes is None else {
                    "data": form, "files": {"file": ("speech.wav", wav_bytes, "audio/wav")}}
                # Never follow a redirect carrying a secret to a different endpoint.
                response = client.post(endpoint, headers=headers, follow_redirects=False, **kwargs)
                if cancel and cancel.is_set():
                    raise errors.Cancelled("Cancelled.")
                if 200 <= response.status_code < 300:
                    result = response.json()
                    if not isinstance(result, dict):
                        raise ValueError
                    # Some compatible gateways encode errors inside HTTP 200 responses.
                    if result.get("error"):
                        raise ProviderError(f"{provider} returned an API error. Check model access and account quota.")
                    return result
                detail = ""
                if response.status_code in (400, 413, 415, 422):
                    try:
                        payload = response.json()
                        error = payload.get("error", payload) if isinstance(payload, dict) else {}
                        if isinstance(error, dict):
                            detail = str(error.get("message") or error.get("type") or "")
                        elif isinstance(error, str):
                            detail = error
                    except (ValueError, TypeError):
                        detail = ""
                last = _status_error(response.status_code, provider, detail)
            except httpx.TimeoutException:
                last = errors.RequestTimeout(f"The request to {provider} timed out.")
            except httpx.TransportError:
                last = errors.NetworkFailure(f"Network problem: could not reach {provider}.")
            except ValueError:
                raise ProviderError(f"{provider} returned an unreadable response.") from None
            if not last.transient or attempt == attempts - 1:
                raise last
            if on_retry:
                on_retry(attempt + 1, last)
            wait(gemini_text.backoff_delay(attempt))
        raise ProviderError(f"{provider} request failed.")  # pragma: no cover
    finally:
        if own:
            client.close()


def _extract_text(data: dict, native_anthropic: bool) -> str:
    try:
        if native_anthropic:
            blocks = data["content"]
            text = "".join(p["text"] for p in blocks if isinstance(p, dict) and p.get("type") == "text")
        else:
            content = data["choices"][0]["message"]["content"]
            text = content if isinstance(content, str) else "".join(
                p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
        return text.strip()
    except (KeyError, IndexError, TypeError, AttributeError):
        return ""


def _messages(history: list[dict]) -> list[dict]:
    messages = []
    for item in history:
        role = item.get("role")
        if role == "model":
            role = "assistant"
        if role not in {"user", "assistant"}:
            raise errors.BadRequest("Conversation history must contain user/model/assistant roles only.")
        text = item.get("text", item.get("content", ""))
        if not isinstance(text, str):
            raise errors.BadRequest("Conversation history text must be a string.")
        messages.append({"role": role, "content": text})
    if not messages:
        raise errors.BadRequest("The conversation is empty.")
    return messages


def generate(api_key: str, model: str, history: list[dict], *, base_url: str, provider: str,
             native_anthropic: bool = False, key_required: bool = True,
             system: str | None = gemini_text.SYSTEM_PROMPT, json_mode: bool = False,
             cancel: threading.Event | None = None, client: httpx.Client | None = None,
             sleep: Callable[[float], None] | None = None,
             on_retry: Callable[[int, ProviderError], None] | None = None) -> str:
    if not model.strip():
        raise errors.BadRequest("No chat model selected. Enter the provider's actual model ID in Settings.")
    messages = _messages(history)
    body = {"model": model, "messages": messages, "stream": False}
    # JSON-object mode requires an instruction to output JSON, even if caller omitted one.
    instruction = system or ""
    if json_mode:
        instruction += "\nReturn only a valid JSON object, with no Markdown fences or commentary."
    if native_anthropic:
        body["max_tokens"] = 4096
        if instruction:
            body["system"] = instruction
    else:
        if instruction:
            messages.insert(0, {"role": "system", "content": instruction})
        if json_mode and provider != "Groq":
            body["response_format"] = {"type": "json_object"}
    data = _request(api_key, base_url, "/messages" if native_anthropic else "/chat/completions",
                    provider=provider, native_anthropic=native_anthropic, key_required=key_required,
                    body=body, cancel=cancel, client=client, sleep=sleep, on_retry=on_retry)
    text = _extract_text(data, native_anthropic)
    if not text:
        raise ProviderError(f"{provider} returned an empty reply (blocked, tool-only, or unsupported response).")
    if json_mode and native_anthropic:
        # Native Messages has no OpenAI response_format. Validate prompt-based JSON, fail closed.
        import json
        try:
            parsed = json.loads(text)
            if not isinstance(parsed, dict):
                raise ValueError
        except ValueError:
            raise CapabilityError("Anthropic did not return a JSON object. This adapter uses prompt-based JSON; "
                                  "it does not promise schema-enforced output.") from None
    return text


def generate_with_image(api_key: str, model: str, prompt: str, jpeg_bytes: bytes, *,
                        base_url: str, provider: str, native_anthropic: bool = False,
                        key_required: bool = True, system: str | None = None,
                        json_mode: bool = False, cancel: threading.Event | None = None,
                        client: httpx.Client | None = None, sleep: Callable[[float], None] | None = None,
                        on_retry: Callable[[int, ProviderError], None] | None = None) -> str:
    if not jpeg_bytes:
        raise errors.BadRequest("No image was supplied.")
    if not model.strip():
        raise errors.BadRequest("No vision model selected.")
    encoded = base64.b64encode(jpeg_bytes).decode("ascii")
    content = [{"type": "text", "text": prompt}]
    if native_anthropic:
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": encoded}})
    else:
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}})
    body = {"model": model, "messages": [{"role": "user", "content": content}], "stream": False}
    instruction = system or ""
    if json_mode:
        instruction += "\nReturn only a valid JSON object, with no Markdown fences or commentary."
    if native_anthropic:
        body["max_tokens"] = 4096
        if instruction:
            body["system"] = instruction
    else:
        if instruction:
            body["messages"].insert(0, {"role": "system", "content": instruction})
        if json_mode and provider != "Groq":
            body["response_format"] = {"type": "json_object"}
    data = _request(api_key, base_url, "/messages" if native_anthropic else "/chat/completions",
                    provider=provider, native_anthropic=native_anthropic, key_required=key_required,
                    body=body, cancel=cancel, client=client, sleep=sleep, on_retry=on_retry)
    text = _extract_text(data, native_anthropic)
    if not text:
        raise ProviderError(f"{provider} returned an empty vision reply. Check that this model supports images.")
    if json_mode and native_anthropic:
        import json
        try:
            if not isinstance(json.loads(text), dict):
                raise ValueError
        except ValueError:
            raise CapabilityError("Anthropic vision did not return a JSON object; prompt-based JSON is not guaranteed.") from None
    return text


def transcribe_wav(api_key: str, model: str, wav_bytes: bytes, *, base_url: str, provider: str,
                   cancel: threading.Event | None = None, client: httpx.Client | None = None,
                   sleep: Callable[[float], None] | None = None,
                   on_retry: Callable[[int, ProviderError], None] | None = None) -> str:
    if not wav_bytes:
        raise errors.BadRequest("No audio was captured.")
    if not model.strip():
        raise errors.BadRequest("No transcription model selected.")
    if len(wav_bytes) > 25 * 1024 * 1024:
        raise errors.BadRequest("This speech adapter accepts WAV recordings up to 25 MB. Record a shorter clip.")
    data = _request(api_key, base_url, "/audio/transcriptions", provider=provider,
                    form={"model": model, "prompt": "JARVIS, WhatsApp, WhatsApp Desktop, Vision, GitHub, "
                                                        "Ollama, OpenRouter, Cerebras, WAKE UP, Hey Jarvis, "
                                                        "Hi Jarvis, thank you, open, send, schedule, screenshot, "
                                                        "camera, microphone, keyboard, mouse, computer"}, wav_bytes=wav_bytes,
                    cancel=cancel, client=client, sleep=sleep, on_retry=on_retry, attempts=2)
    text = data.get("text")
    if not isinstance(text, str):
        raise ProviderError(f"{provider} returned an unreadable transcript.")
    return text.strip()
