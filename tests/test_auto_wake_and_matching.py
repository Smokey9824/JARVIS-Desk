from types import SimpleNamespace
from jarvis.actions import builtin
from jarvis.actions.registry import Context, ActionError


def _ctx():
    return Context(open_url=lambda u: True, start_file=lambda p: None,
                   snapshot_text=lambda: '', http_get_json=lambda u: {}, list_apps=lambda: {},
                   pc_control=lambda: True)


def test_steam_uninstall_resolves_single_fuzzy_manifest(monkeypatch):
    games=[{'name':'Meltdown Core Demo (Windows)', 'appid':'12345', 'manifest':'/tmp/appmanifest_12345.acf'}]
    monkeypatch.setattr(builtin, 'installed_steam_games', lambda: games)
    args, question=builtin._steam_uninstall_prepare({'game':'Meltdown Core Demo'}, _ctx())
    assert args['appid']=='12345' and 'Meltdown Core Demo (Windows)' in question and 'matched' in question


def test_steam_uninstall_does_not_guess_between_similar_manifests(monkeypatch):
    games=[{'name':'Portal 2', 'appid':'1', 'manifest':'a'}, {'name':'Portal Stories: Mel', 'appid':'2', 'manifest':'b'}]
    monkeypatch.setattr(builtin, 'installed_steam_games', lambda: games)
    try:
        builtin._steam_uninstall_prepare({'game':'Portal'}, _ctx())
    except ActionError as exc:
        assert 'Several installed' in str(exc)
    else:
        raise AssertionError('ambiguous game must not be guessed')


def test_windows_app_uninstall_uses_winget_name_and_confirmation():
    prepared, question = builtin._windows_app_prepare({'name': 'Interpreter'}, _ctx())
    assert prepared['name'] == 'Interpreter'
    assert "'Interpreter'" in question and 'winget' in question


def test_windows_app_uninstall_does_not_use_gui_task():
    calls = []
    ctx = _ctx()
    ctx.command_exec = lambda command, cwd: calls.append(command) or 'Successfully uninstalled'
    result = builtin._windows_app_uninstall({'name': 'Interpreter'}, ctx)
    assert result.ok and "winget uninstall" in calls[0]
    assert "--exact" in calls[0]


def test_non_windows_registry_scan_is_empty(monkeypatch):
    monkeypatch.setattr(builtin.os, 'name', 'posix')
    assert builtin.installed_windows_apps() == []
