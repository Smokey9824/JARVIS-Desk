"""Gemini Live API client (WebSocket BidiGenerateContent), no UI code.

Endpoint (v1beta): wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=...
First message: {"setup": {"model": "models/<id>", "generationConfig": {"responseModalities": ["AUDIO"]}, ...}}
Audio in: {"realtimeInput": {"audio": {"data": <b64 PCM16 16kHz LE mono>, "mimeType": "audio/pcm;rate=16000"}}}
Server: serverContent.modelTurn.parts[].inlineData (audio/pcm;rate=24000), serverContent.interrupted,
        serverContent.turnComplete, setupComplete.
"""
from __future__ import annotations

import asyncio
import base64
import json
import re
from typing import Awaitable, Callable

from . import errors

WS_URL = (
    "wss://generativelanguage.googleapis.com/ws/"
    "google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent"
)
INPUT_MIME = "audio/pcm;rate=16000"
SYSTEM = (
    "You are JARVIS, a concise desktop assistant. Speak English only. "
    "You cannot control the computer in this voice session; never claim you did."
)


NAME_GATE = (" Respond ONLY when the user's sentence begins with the word 'Jarvis' (or 'Hey Jarvis'). "
             "If it does not, stay completely silent and say nothing.")


def build_setup(model: str, require_name: bool = False) -> dict:
    name = model if model.startswith("models/") else f"models/{model}"
    return {
        "setup": {
            "model": name,
            "generationConfig": {"responseModalities": ["AUDIO"]},
            "systemInstruction": {"parts": [{"text": SYSTEM + (NAME_GATE if require_name else "")}]},
            "inputAudioTranscription": {},
            "outputAudioTranscription": {},
        }
    }


def build_audio_message(pcm: bytes) -> str:
    return json.dumps(
        {"realtimeInput": {"audio": {"data": base64.b64encode(pcm).decode("ascii"), "mimeType": INPUT_MIME}}}
    )


def parse_server_message(raw: str | bytes) -> list[tuple[str, object]]:
    """Return events: ('ready',None) ('audio',(bytes,rate)) ('interrupted',None) ('turn_complete',None)
    ('in_text',str) ('out_text',str) ('go_away',None)."""
    try:
        msg = json.loads(raw)
    except ValueError:
        return []
    out: list[tuple[str, object]] = []
    if "setupComplete" in msg:
        out.append(("ready", None))
    if "goAway" in msg:
        out.append(("go_away", None))
    sc = msg.get("serverContent")
    if isinstance(sc, dict):
        for part in (sc.get("modelTurn") or {}).get("parts", []) or []:
            inl = part.get("inlineData")
            if inl and inl.get("data"):
                m = re.search(r"rate=(\d+)", inl.get("mimeType", ""))
                out.append(("audio", (base64.b64decode(inl["data"]), int(m.group(1)) if m else 24000)))
        if sc.get("interrupted"):
            out.append(("interrupted", None))
        if (sc.get("inputTranscription") or {}).get("text"):
            out.append(("in_text", sc["inputTranscription"]["text"]))
        if (sc.get("outputTranscription") or {}).get("text"):
            out.append(("out_text", sc["outputTranscription"]["text"]))
        if sc.get("turnComplete"):
            out.append(("turn_complete", None))
    return out


class LiveSession:
    """Async session. Create inside an asyncio loop; call run() as a task."""

    def __init__(self, api_key: str, model: str, on_event: Callable[[str, object], None]):
        if not api_key:
            raise errors.MissingCredentials("No Gemini API key. Open Settings and add your key.")
        self._key, self._model, self._emit = api_key, model, on_event
        self._ws = None
        self._stop = asyncio.Event()

    async def run(self) -> None:
        import websockets
        from websockets.exceptions import ConnectionClosed, InvalidStatus

        try:
            async with websockets.connect(f"{WS_URL}?key={self._key}", max_size=16_000_000) as ws:
                self._ws = ws
                await ws.send(json.dumps(build_setup(self._model, getattr(self, "_require_name", False))))
                while not self._stop.is_set():
                    try:
                        raw = await asyncio.wait_for(ws.recv(), timeout=0.5)
                    except asyncio.TimeoutError:
                        continue
                    for ev, payload in parse_server_message(raw):
                        self._emit(ev, payload)
        except InvalidStatus as exc:
            code = getattr(getattr(exc, "response", None), "status_code", 0)
            raise errors.from_status(code) from None
        except ConnectionClosed:
            if not self._stop.is_set():
                raise errors.NetworkFailure("Live connection closed.") from None
        except OSError:
            raise errors.NetworkFailure("Network problem: could not reach Gemini Live.") from None
        finally:
            self._ws = None

    async def send_audio(self, pcm: bytes) -> None:
        if self._ws is not None and not self._stop.is_set() and pcm:
            await self._ws.send(build_audio_message(pcm))

    async def stop(self) -> None:
        self._stop.set()
        ws = self._ws
        if ws is not None:
            try:
                await ws.close()
            except Exception:
                pass
