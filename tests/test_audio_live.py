import base64
import json

from jarvis.audio.capture import UtteranceRecorder
from jarvis.audio.mic import BLOCK, pcm_to_wav
from jarvis.providers import gemini_live


def tone(amp):
    import numpy as np
    return (np.ones(BLOCK) * amp).astype("int16").tobytes()


def test_recorder_stops_on_silence_after_speech():
    r = UtteranceRecorder(silence_s=0.5)
    for _ in range(5):
        r.feed(tone(8000))
    assert r.heard_speech and not r.done.is_set()
    for _ in range(10):
        r.feed(tone(0))
    assert r.done.is_set() and r.reason == "silence"
    assert len(r.finish()) > 0 and r.finish() == b""


def test_recorder_no_speech_timeout():
    r = UtteranceRecorder(no_speech_s=0.4)
    for _ in range(10):
        r.feed(tone(0))
    assert r.done.is_set() and r.reason == "no_speech" and not r.heard_speech


def test_wav_header():
    w = pcm_to_wav(tone(0))
    assert w[:4] == b"RIFF"


def test_live_setup_and_audio_messages():
    s = gemini_live.build_setup("gemini-3.8-live")["setup"]
    assert s["model"] == "models/gemini-3.8-live" and s["generationConfig"]["responseModalities"] == ["AUDIO"]
    m = json.loads(gemini_live.build_audio_message(b"\x00\x01"))
    assert m["realtimeInput"]["audio"]["mimeType"] == "audio/pcm;rate=16000"
    assert base64.b64decode(m["realtimeInput"]["audio"]["data"]) == b"\x00\x01"


def test_live_parse_events():
    raw = json.dumps({"serverContent": {"modelTurn": {"parts": [{"inlineData": {"mimeType": "audio/pcm;rate=24000", "data": base64.b64encode(b"ab").decode()}}]},
                                         "interrupted": True, "turnComplete": True,
                                         "inputTranscription": {"text": "hi"}, "outputTranscription": {"text": "yo"}}})
    ev = [e for e, _ in gemini_live.parse_server_message(raw)]
    assert ev == ["audio", "interrupted", "in_text", "out_text", "turn_complete"]
    assert gemini_live.parse_server_message("not json") == []
    assert gemini_live.parse_server_message(json.dumps({"setupComplete": {}})) == [("ready", None)]
