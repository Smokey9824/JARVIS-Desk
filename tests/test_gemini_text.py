import httpx
import pytest

from jarvis.providers import errors, gemini_text


def client_for(statuses, body=None):
    calls = {"n": 0}

    def handler(req):
        i = min(calls["n"], len(statuses) - 1)
        calls["n"] += 1
        assert req.headers["x-goog-api-key"] == "K"
        s = statuses[i]
        if isinstance(s, Exception):
            raise s
        if s == 200:
            return httpx.Response(200, json=body or {"candidates": [{"content": {"parts": [{"text": " hi "}]}}]})
        return httpx.Response(s, text="RAW PROVIDER BODY secret")
    return httpx.Client(transport=httpx.MockTransport(handler)), calls


def gen(statuses, **kw):
    c, calls = client_for(statuses)
    sleeps = []
    try:
        out = gemini_text.generate("K", "m", [{"role": "user", "text": "x"}], client=c, sleep=sleeps.append, **kw)
    except Exception as e:
        return e, calls, sleeps
    return out, calls, sleeps


def test_success():
    out, calls, _ = gen([200])
    assert out == "hi" and calls["n"] == 1


@pytest.mark.parametrize("status,exc", [(401, errors.InvalidKey), (403, errors.InvalidKey), (404, errors.ModelUnavailable),
                                        (400, errors.BadRequest)])
def test_non_transient_not_retried(status, exc):
    out, calls, sleeps = gen([status])
    assert isinstance(out, exc) and calls["n"] == 1 and not sleeps
    assert "RAW" not in out.message


@pytest.mark.parametrize("status,exc", [(503, errors.Overloaded), (429, errors.RateLimited)])
def test_transient_retried_then_bounded(status, exc):
    out, calls, sleeps = gen([status])
    assert isinstance(out, exc) and calls["n"] == gemini_text.MAX_ATTEMPTS
    assert len(sleeps) == gemini_text.MAX_ATTEMPTS - 1
    assert "RAW" not in out.message


def test_recovers_after_503():
    out, calls, _ = gen([503, 503, 200])
    assert out == "hi" and calls["n"] == 3


def test_timeout_and_network_distinct():
    out, _, _ = gen([httpx.ReadTimeout("t")])
    assert isinstance(out, errors.RequestTimeout)
    out, _, _ = gen([httpx.ConnectError("c")])
    assert isinstance(out, errors.NetworkFailure)


def test_missing_key():
    with pytest.raises(errors.MissingCredentials):
        gemini_text.generate("", "m", [{"role": "user", "text": "x"}])


def test_backoff_exponential_jitter_capped():
    assert gemini_text.backoff_delay(0, lambda: 1.0) == 1.0
    assert gemini_text.backoff_delay(2, lambda: 1.0) == 4.0
    assert gemini_text.backoff_delay(10, lambda: 1.0) == gemini_text.MAX_DELAY
    assert gemini_text.backoff_delay(2, lambda: 0.0) == 2.0


def test_cancel_stops_retry():
    import threading
    ev = threading.Event()
    c, calls = client_for([503])
    ev.set()
    with pytest.raises(errors.Cancelled):
        gemini_text.generate("K", "m", [{"role": "user", "text": "x"}], client=c, cancel=ev)
    assert calls["n"] == 0


def test_empty_reply_is_error():
    c, _ = client_for([200], body={"candidates": []})
    with pytest.raises(errors.ProviderError):
        gemini_text.generate("K", "m", [{"role": "user", "text": "x"}], client=c)


def test_transcription_preserves_hebrew_in_original_language():
    import json
    seen=[]
    def handler(req):
        seen.append(json.loads(req.content))
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":"פתח את המייל שלי"}]}}]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        assert gemini_text.transcribe_wav('K','m',b'RIFFmock',client=c) == 'פתח את המייל שלי'
    prompt=seen[0]['contents'][0]['parts'][1]['text']
    assert 'original language' in prompt and 'Hebrew' in prompt
    assert 'English speech' not in prompt
