"""A video request is one job: search YouTube and play the video. Never also a Google search or YouTube's home page."""
import json

import pytest

from jarvis.actions import builtin, intents
from jarvis.actions.planner import Step, parse_plan, tidy_video_steps
from jarvis.actions.registry import Context


def ctx():
    return Context(open_url=lambda url: True, start_file=lambda _: None, snapshot_text=lambda: "",
                   http_get_json=lambda _: {}, list_apps=lambda: {}, pc_control=lambda: True, keys=[].append)


@pytest.mark.parametrize(("text", "query"), [
    ("open youtube and search spongebob", "spongebob"),
    ("Jarvis, open YouTube and play SpongeBob", "SpongeBob"),
    ("open a youtube video of spongebob", "spongebob"),
    ("play spongebob on youtube", "spongebob"),
    ("show me a video about cats", "cats"),
    ("search youtube for lofi music", "lofi music"),
    ("תפתח יוטיוב ותחפש בובספוג", "בובספוג"),
    ("ג'ארוויס תפתח יוטיוב ותחפש בובספוג", "בובספוג"),
    ("פתח את יוטיוב ותנגן בובספוג", "בובספוג"),
    ("תפתח סרטון של בובספוג ביוטיוב", "בובספוג"),
    ("תפתח לי סרטון של בובספוג", "בובספוג"),
    ("תחפש ביוטיוב בובספוג", "בובספוג"),
])
def test_video_requests_are_one_youtube_search(text, query):
    plan = intents.quick_plan(text, builtin.build_registry(), ctx())
    assert plan is not None
    assert [(s.action, s.args) for s in plan.steps] == [("youtube_search", {"query": query})]


@pytest.mark.parametrize("text", ["open youtube", "פתח את יוטיוב", "search the weather in tel aviv", "play music", "open chrome"])
def test_non_video_requests_are_not_youtube_searches(text):
    assert intents.youtube_intent(text) is None


def test_model_plan_youtube_home_plus_google_becomes_youtube_search():
    raw = json.dumps({"reply": "ok", "steps": [{"action": "open_website", "args": {"site": "youtube"}},
                                               {"action": "google_search", "args": {"query": "SpongeBob"}}]})
    plan = parse_plan(raw, builtin.build_registry())
    assert [(s.action, s.args) for s in plan.steps] == [("youtube_search", {"query": "SpongeBob"})]


def test_duplicate_google_search_is_dropped_but_other_steps_stay():
    steps = tidy_video_steps([Step("youtube_search", {"query": "spongebob"}), Step("google_search", {"query": "spongebob"})])
    assert [s.action for s in steps] == ["youtube_search"]
    assert tidy_video_steps([Step("google_search", {"query": "weather"})])[0].action == "google_search"
    assert [s.action for s in tidy_video_steps([Step("open_website", {"site": "youtube"})])] == ["open_website"]


def test_planner_prompt_explains_the_jobs():
    from jarvis.actions.planner import planner_system_prompt
    prompt = planner_system_prompt(builtin.build_registry())
    assert "youtube_search" in prompt and "never add google_search" in prompt
