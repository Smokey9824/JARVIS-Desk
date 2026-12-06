import threading

import pytest

from jarvis.actions import apps, builtin
from jarvis.actions.executor import execute
from jarvis.actions.planner import MAX_STEPS, parse_plan
from jarvis.actions.registry import ActionError, Context


def make_ctx(**over):
    opened, started = [], []
    d = dict(open_url=lambda u: opened.append(u) or True, start_file=started.append,
             snapshot_text=lambda: "CPU: 1%", http_get_json=lambda u: {"items": [{"id": 440, "name": "Team Fortress 2", "price": None}]},
             list_apps=lambda: {"discord": "C:/x/Discord.lnk"}, pc_control=lambda: True,
             command_exec=lambda command, cwd: "Command finished; exit code 0.\nSuccessfully installed")
    d.update(over)
    ctx = Context(**d)
    ctx.opened, ctx.started = opened, started
    return ctx


REG = builtin.build_registry()


def run(raw, confirm=lambda q: True, ctx=None):
    ctx = ctx or make_ctx()
    logs = []
    res = execute(parse_plan(raw, REG), REG, ctx, lambda l, t: logs.append((l, t)), confirm)
    return res, logs, ctx


def test_plan_rejects_unknown_and_shell():
    plan = parse_plan('{"reply":"","steps":[{"action":"run_shell","args":{"cmd":"del /s"}},{"action":"open_website","args":{"site":"youtube"}}]}', REG)
    assert [s.action for s in plan.steps] == ["open_website"] and plan.problems


def test_plan_caps_steps_and_handles_prose():
    steps = ",".join('{"action":"system_stats","args":{}}' for _ in range(MAX_STEPS + 3))
    assert len(parse_plan('{"reply":"","steps":[%s]}' % steps, REG).steps) == MAX_STEPS
    assert parse_plan("Just chatting", REG).reply == "Just chatting"
    assert parse_plan("```json\n{\"reply\":\"hi\",\"steps\":[]}\n```", REG).reply == "hi"


def test_open_site_and_search():
    res, _, ctx = run('{"steps":[{"action":"open_website","args":{"site":"YouTube"}},{"action":"google_search","args":{"query":"a b&c"}}]}')
    assert all(r.ok for r in res)
    # "Open YouTube" + "Google X" from the model means "find X on YouTube": one YouTube search, no Google tab.
    assert ctx.opened == ["https://www.youtube.com/results?search_query=a+b%26c"]


def test_bad_site_rejected():
    with pytest.raises(ActionError):
        builtin.resolve_site("javascript:alert(1)")
    with pytest.raises(ActionError):
        builtin.resolve_site("not a site")


def test_open_app_uses_shortcut_only():
    res, _, ctx = run('{"steps":[{"action":"open_app","args":{"name":"Discord"}}]}')
    assert res[0].ok and ctx.started == ["C:/x/Discord.lnk"]
    res, _, ctx = run('{"steps":[{"action":"open_app","args":{"name":"nonexistent"}}]}')
    assert not res[0].ok and not ctx.started


def test_failure_reported_not_success():
    res, _, _ = run('{"steps":[{"action":"open_website","args":{"site":"youtube"}}]}', ctx=make_ctx(open_url=lambda u: False))
    assert not res[0].ok


def test_steam_requires_confirmation():
    asked = []
    res, _, ctx = run('{"steps":[{"action":"steam_install","args":{"game":"tf2"}}]}', confirm=lambda q: asked.append(q) or False)
    assert asked and not ctx.started and not res[0].ok
    res, _, ctx = run('{"steps":[{"action":"steam_install","args":{"game":"tf2"}}]}')
    assert ctx.started == ["steam://install/440"] and "can't confirm" in res[0].message


def test_download_uses_winget_after_confirmation():
    asked = []
    res, _, ctx = run('{"steps":[{"action":"download_software","args":{"name":"7zip"}}]}', confirm=lambda q: asked.append(q) or False)
    assert asked and not ctx.opened
    res, _, ctx = run('{"steps":[{"action":"download_software","args":{"name":"7zip"}}]}')
    assert res[0].ok and "winget" in res[0].message.lower()


def test_decline_stops_remaining_steps():
    res, _, ctx = run('{"steps":[{"action":"download_software","args":{"name":"x"}},{"action":"open_website","args":{"site":"youtube"}}]}',
                      confirm=lambda q: False)
    assert len(res) == 1 and not ctx.opened


def test_temp_clean_only_deletes_direct_children(tmp_path, monkeypatch):
    import os
    import time
    monkeypatch.setenv("TEMP", str(tmp_path))
    old = tmp_path / "old.tmp"; old.write_text("x")
    sub = tmp_path / "sub"; sub.mkdir(); nested = sub / "n.tmp"; nested.write_text("x")
    t = time.time() - 3 * 86400
    os.utime(old, (t, t)); os.utime(nested, (t, t))
    outside = tmp_path.parent / "outside.tmp"; outside.write_text("keep")
    asked = []
    res, _, _ = run('{"steps":[{"action":"optimize_performance","args":{"files":["%s"]}}]}' % str(outside).replace("\\", "/"),
                    confirm=lambda q: asked.append(q) or True)
    assert asked and "Delete 1 temporary" in asked[0]
    assert not old.exists() and nested.exists() and outside.exists()
    # handler itself refuses paths outside temp even if args are tampered with
    r = builtin._temp_clean({"files": [str(outside), str(nested)]}, make_ctx())
    assert outside.exists() and nested.exists() and "skipped 2" in r.message


def test_cancel_between_steps():
    ev = threading.Event(); ev.set()
    ctx = make_ctx()
    res = execute(parse_plan('{"steps":[{"action":"open_website","args":{"site":"youtube"}}]}', REG), REG, ctx, lambda *a: None, lambda q: True, ev)
    assert res == [] and not ctx.opened


def test_find_app():
    a = {"discord": 1, "google chrome": 2, "visual studio code": 3}
    assert apps.find_app("Discord", a)[0] == "discord"
    assert apps.find_app("chrome", a)[0] == "google chrome"
    assert apps.find_app("zzzz", a) is None


def test_open_folder_whitelist():
    res, _, ctx = run('{"steps":[{"action":"open_folder","args":{"folder":"C:/Windows/System32"}}]}')
    assert not res[0].ok and not ctx.started
