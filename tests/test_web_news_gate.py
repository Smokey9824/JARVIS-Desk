import pytest

from jarvis.actions import builtin, intents
from jarvis.actions.registry import Context
from jarvis.actions.web import first_youtube_video
from jarvis.audio.wake import strip_name_prefix

HTML = '..."adRenderer":{"videoId":"AAAAAAAAAAA"}..."videoRenderer":{"videoId":"dQw4w9WgXcQ","thumbnail"...'


def make(opened, **kw):
    return Context(open_url=lambda u: opened.append(u) or True, start_file=lambda _: None,
                   snapshot_text=lambda: "", http_get_json=lambda _: {}, list_apps=lambda: {}, **kw)


def test_youtube_opens_first_video():
    opened = []
    res = builtin._youtube({"query": "rick roll"}, make(opened, http_get_text=lambda u: HTML))
    assert opened == ["https://www.youtube.com/watch?v=dQw4w9WgXcQ"] and res.ok


def test_youtube_falls_back_to_results():
    opened = []
    def boom(u): raise OSError
    builtin._youtube({"query": "a b"}, make(opened, http_get_text=boom))
    assert opened == ["https://www.youtube.com/results?search_query=a+b"]
    assert first_youtube_video("x", None) is None


def test_google_search_answers_when_available_else_opens_browser():
    opened = []
    res = builtin._google_search({"query": "who won"}, make(opened, web_answer=lambda q: "Team A won."))
    assert res.message == "Team A won." and opened == []
    builtin._google_search({"query": "x y"}, make(opened, web_answer=lambda q: ""))
    assert opened == ["https://www.google.com/search?q=x+y"]


@pytest.mark.parametrize("text,rest", [
    ("Jarvis open youtube", "open youtube"), ("hey jarvis, what time is it", "what time is it"),
    ("ג'רוויס תפתח יוטיוב", "תפתח יוטיוב"), ("גרביס מה השעה", "מה השעה"), ("Jarvis", ""),
    ("open youtube", None), ("my jarvis app is nice", None), ("what is jarvis", None)])
def test_name_prefix(text, rest):
    assert strip_name_prefix(text) == rest


@pytest.mark.parametrize("text", ["חפש לי מוזיקה רגועה ביוטיוב", "חפש ביוטיוב מוזיקה רגועה", "play lofi on youtube"])
def test_youtube_intents(text):
    step = intents.quick_plan(text, builtin.build_registry(), make([])).steps[0]
    assert step.action == "youtube_search" and "רגועה" in step.args["query"] or "lofi" in step.args["query"]


def test_news_regex():
    from jarvis.controller import NEWS_RE
    for t in ["חדשות מהעולם", "תקריא לי חדשות מהעולם", "world news", "WORLD NEWS please", "show me the news", "מה חדש בעולם"]:
        assert NEWS_RE.search(t), t
    assert not NEWS_RE.search("open youtube")
