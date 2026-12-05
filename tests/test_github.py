import os
import subprocess
from pathlib import Path

import pytest

from jarvis.actions import builtin
from jarvis.actions.intents import quick_plan
from jarvis.actions.planner import parse_plan
from jarvis.actions.registry import Context
from jarvis.system import github_tools


def ctx(**over):
    values = dict(open_url=lambda _: True, start_file=lambda _: None,
                  snapshot_text=lambda: "", http_get_json=lambda _: {},
                  list_apps=lambda: {})
    values.update(over)
    return Context(**values)


def test_connector_entrypoint_is_preferred(monkeypatch, tmp_path):
    gh = tmp_path / "connectors" / "github" / ("gh.cmd" if os.name == "nt" else "gh")
    gh.parent.mkdir(parents=True)
    gh.write_text("#!/bin/sh\n")
    monkeypatch.setenv("MANUS_CONFIG_HOME", str(tmp_path))
    monkeypatch.setattr(github_tools.shutil, "which", lambda _: "/usr/bin/gh")
    assert github_tools._gh_argv("auth", "status")[0] == str(gh)


def test_list_uses_fixed_argv_and_no_shell(monkeypatch):
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, '[{"nameWithOwner":"octo/demo","isPrivate":true}]', "")

    monkeypatch.setattr(github_tools, "_connector_path", lambda: None)
    monkeypatch.setattr(github_tools.shutil, "which", lambda _: "/usr/bin/gh")
    monkeypatch.setattr(github_tools.subprocess, "run", fake_run)
    repos = github_tools.list_repositories()
    assert repos[0]["nameWithOwner"] == "octo/demo"
    argv, kwargs = calls[0]
    assert argv == ["/usr/bin/gh", "repo", "list", "--limit", "30", "--json", "nameWithOwner,description,isPrivate,url"]
    assert kwargs["shell"] is False and kwargs["check"] is False


def test_repo_and_path_validation_prevents_execution(monkeypatch, tmp_path):
    called = []
    monkeypatch.setattr(github_tools.subprocess, "run", lambda *a, **k: called.append(1))
    with pytest.raises(github_tools.GitHubError):
        github_tools.clone_repository("--upload-pack=evil")
    with pytest.raises(github_tools.GitHubError):
        github_tools.clone_repository("octo/demo", "relative/path")
    assert not called
    not_dir = tmp_path / "file"
    not_dir.write_text("x")
    with pytest.raises(github_tools.GitHubError):
        github_tools.clone_repository("octo/demo", not_dir)


def test_errors_redact_token(monkeypatch):
    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 1, "", "bad github_pat_abcdefghijklmnopqrstuvwxyz")

    monkeypatch.setattr(github_tools.subprocess, "run", fake_run)
    with pytest.raises(github_tools.GitHubError) as exc:
        github_tools.list_repositories()
    assert "github_pat_" not in str(exc.value)
    assert "[redacted]" in str(exc.value)


def test_registered_clone_is_sensitive_and_requires_confirmation():
    reg = builtin.build_registry()
    action = reg.get("clone_github_repo")
    assert action and action.sensitive and action.prepare
    asked = []
    clone = lambda repo, destination: f"cloned {repo}"
    c = ctx(pc_control=lambda: True, github_clone_repo=clone)
    plan = parse_plan('{"steps":[{"action":"clone_github_repo","args":{"repo":"octo/demo"}}]}', reg)
    from jarvis.actions.executor import execute
    results = execute(plan, reg, c, lambda *_: None, lambda q: asked.append(q) or False)
    assert results and not results[0].ok
    assert asked and "octo/demo" in asked[0]


def test_github_intents_are_offline():
    reg = builtin.build_registry()
    plan = quick_plan("list my github repositories", reg, ctx())
    assert plan and plan.steps[0].action == "list_github_repos"
    plan = quick_plan("clone github repo octo/demo", reg, ctx())
    assert plan and plan.steps[0].action == "clone_github_repo"
