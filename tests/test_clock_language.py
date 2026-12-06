"""Time/date come from the PC clock (never a Google search); the language setting offers 5 languages, not Hebrew."""
from datetime import datetime

import pytest

from jarvis import config
from jarvis.system import clock

NOW = datetime(2026, 12, 6, 15, 7)   # a Sunday


@pytest.mark.parametrize(("text", "answer"), [
    ("what time is it", "It's 3:07 PM."),
    ("What time is it?", "It's 3:07 PM."),
    ("מה השעה", "השעה 15:07."),
    ("מה השעה עכשיו?", "השעה 15:07."),
    ("מה התאריך היום", "היום יום ראשון, 6 בדצמבר 2026."),
    ("what day is it", "Today is Sunday, December 6, 2026."),
    ("¿Qué hora es?", "Son las 15:07."),
    ("quelle heure est-il ?", "Il est 15 h 07."),
    ("现在几点", "现在是15点07分。"),
    ("अभी कितने बजे हैं", "अभी 15:07 बजे हैं।"),
])
def test_clock_answers_in_the_users_language(text, answer):
    assert clock.clock_reply(text, "auto", NOW) == answer


@pytest.mark.parametrize("text", ["what time is it in tokyo", "מה השעה בניו יורק", "what time does the store close",
                                  "what is the time difference with london", "open youtube"])
def test_other_questions_are_not_clock_questions(text):
    assert clock.clock_reply(text, "auto", NOW) is None


def test_chosen_language_wins():
    assert clock.clock_reply("what time is it", "es", NOW) == "Son las 15:07."
    assert clock.clock_reply("מה השעה", "fr", NOW) == "Il est 15 h 07."
    assert clock.clock_reply("what's the date", "zh", NOW) == "今天是2026年12月6日，星期日。"


def test_language_options_are_the_five_most_spoken_without_hebrew(monkeypatch, tmp_path):
    assert list(clock.LANGUAGES) == ["en", "zh", "hi", "es", "fr"]
    monkeypatch.setenv("APPDATA", str(tmp_path))
    (tmp_path / "JARVIS").mkdir()
    (tmp_path / "JARVIS" / "settings.json").write_text('{"response_language": "he"}', encoding="utf-8")
    assert config.Settings.load().response_language == "auto"


def test_planner_is_told_not_to_google_the_time():
    from jarvis.actions import builtin
    from jarvis.actions.planner import planner_system_prompt
    assert "never for the current time or date" in planner_system_prompt(builtin.build_registry())
