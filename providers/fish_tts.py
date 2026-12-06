"""Fish Audio TTS (POST https://api.fish.audio/v1/tts).

Docs: Authorization: Bearer <key>, `model` header, JSON {text, reference_id, format}.
The voice model (reference_id) is the one the user configured; we never substitute another.
We request WAV so it can be played without extra decoders.
"""
from __future__ import annotations

import httpx

from . import errors

URL = "https://api.fish.audio/v1/tts"
MODEL_HEADER = "s2-pro"  # documented TTS model header value
MAX_CHARS = 1500
CHUNK_CHARS = 280
MAX_CHUNKS = 14


def split_text(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    """Split on sentence boundaries so speech is never cut mid-sentence."""
    import re
    text = re.sub(r"\s+", " ", text.strip())
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks, cur = [], ""
    for sent in sentences:
        while len(sent) > limit:  # very long sentence: break at a comma/space
            cut = max(sent.rfind(", ", 0, limit), sent.rfind(" ", 0, limit))
            cut = cut if cut > 40 else limit
            if cur:
                chunks.append(cur); cur = ""
            chunks.append(sent[:cut].strip()); sent = sent[cut:].strip(" ,")
        if cur and len(cur) + 1 + len(sent) > limit:
            chunks.append(cur); cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur:
        chunks.append(cur)
    return [c for c in chunks if c]


def synthesize_wav(api_key: str, voice_id: str, text: str, timeout: float = 30.0) -> bytes:
    if not api_key or not voice_id:
        raise errors.MissingCredentials("Fish Audio key or voice model ID is not configured.")
    text = text.strip()[:MAX_CHARS]
    if not text:
        raise errors.BadRequest("Nothing to speak.")
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post(
                URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "model": MODEL_HEADER,
                },
                json={"text": text, "reference_id": voice_id, "format": "wav"},
            )
    except httpx.TimeoutException:
        raise errors.RequestTimeout("Fish Audio timed out.")
    except httpx.TransportError:
        raise errors.NetworkFailure("Could not reach Fish Audio.")
    if r.status_code == 200 and r.content:
        return r.content
    if r.status_code in (401, 403):
        raise errors.InvalidKey("Fish Audio rejected the key.")
    if r.status_code == 404:
        raise errors.ModelUnavailable("Fish Audio voice model not found. Check the voice ID in Settings.")
    if r.status_code == 429:
        raise errors.RateLimited("Fish Audio rate limit reached.")
    raise errors.ProviderError(f"Fish Audio failed ({r.status_code}).")
