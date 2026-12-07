"""Local Ollama chat: native API with a big enough context, no thinking, capped length, stoppable; and the request watchdog."""
import json
import threading

import httpx
import pytest

from jarvis.providers import errors, ollama


def _client(lines, seen):
    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, content="\n".join(json.dumps(x) for x in lines).encode())
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_chat_uses_native_api_with_context_and_no_thinking():
    seen = []
    lines = [{"message": {"content": '{"reply": "hi",'}}, {"message": {"content": ' "steps": []}'}, "done": True}]
    history = [{"role": "user" if i % 2 == 0 else "model", "text": f"m{i}"} for i in range(30)]
    out = ollama.chat("http://localhost:11434/v1", "gemma4:12b", history, system="SYS", json_mode=True,
                      client=_client(lines, seen))
    assert out == '{"reply": "hi", "steps": []}'
    body = seen[0]
    assert body["think"] is False and body["format"] == "json" and body["stream"] is True
    assert body["options"]["num_ctx"] >= 8192 and body["options"]["num_predict"] <= 2048
    assert body["messages"][0]["role"] == "system" and len(body["messages"]) == ollama.HISTORY_TURNS + 1
    assert body["messages"][-1]["content"] == "m29"


def test_chat_can_be_cancelled_mid_answer():
    cancel = threading.Event()
    cancel.set()
    with pytest.raises(errors.Cancelled):
        ollama.chat("http://127.0.0.1:11434", "m", [{"role": "user", "text": "hi"}], cancel=cancel,
                    client=_client([{"message": {"content": "x"}}, {"done": True}], []))


def test_empty_reply_is_an_error_not_a_hang():
    with pytest.raises(errors.ProviderError):
        ollama.chat("http://127.0.0.1:11434", "m", [{"role": "user", "text": "hi"}],
                    client=_client([{"message": {"content": ""}, "done": True}], []))


def test_remote_endpoint_is_refused():
    with pytest.raises(errors.ProviderError):
        ollama.chat("http://example.com:11434", "m", [{"role": "user", "text": "hi"}])


def test_watchdog_stops_a_stuck_request_and_frees_jarvis(monkeypatch):
    from jarvis import controller
    timers = []
    monkeypatch.setattr(controller.threading, "Timer", lambda *a, **k: timers.append(a) or type(
        "T", (), {"start": lambda _s: None, "daemon": False})())

    class Stub:
        _busy, _thinking, _confirm_pending, _request_serial, _epoch = True, True, False, 7, 0
        _hlock = threading.Lock()
        _cancel = threading.Event()
        _timed_out = False
        _request_watchdog = None   # only passed to the (fake) timer

        def __init__(self):
            self.msgs, self.logs, self.finished = [], [], 0
            self.message = type("S", (), {"emit": lambda _s, *a: self.msgs.append(a)})()
            self.log = type("S", (), {"emit": lambda _s, *a: self.logs.append(a)})()

        def _finish_request(self):
            self.finished += 1
            self._busy = False

    stub = Stub()
    controller.Assistant._request_watchdog(stub, 6)          # an older request: ignored
    assert not stub._cancel.is_set()
    stub._thinking = False
    controller.Assistant._request_watchdog(stub, 7)          # speaking, not waiting on the AI: ignored
    assert not stub._cancel.is_set()
    stub._thinking = True
    controller.Assistant._request_watchdog(stub, 7)
    assert stub._cancel.is_set() and stub._timed_out and timers   # a second check is scheduled
    controller.Assistant._request_watchdog(stub, 7, True)    # still stuck 10 s later
    assert stub.finished == 1 and stub._epoch == 1 and stub.msgs[-1][1] == controller.TIMEOUT_MSG
