"""Bounded action tests: all launch/network/process/IMAP side effects are mocked."""
import email
import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from jarvis.actions import builtin, desktop, mail
from jarvis.actions.executor import execute
from jarvis.actions.intents import quick_plan
from jarvis.actions.planner import MAX_STEPS, Plan, Step, parse_plan, planner_system_prompt
from jarvis.actions.registry import ActionError, Context
from jarvis.providers.errors import Cancelled


@pytest.fixture
def context():
    starts, commands = [], []
    c = Context(open_url=lambda _: True, start_file=starts.append, snapshot_text=lambda: "CPU: 1%",
                http_get_json=lambda _: {"items": [{"id": 440, "name": "Team Fortress 2", "price": None}]},
                list_apps=lambda: {"notepad": "C:/mock/notepad.lnk"}, pc_control=lambda: True,
                mail_read=lambda limit: f"Read-only inbox report for {limit} messages.",
                command_exec=lambda command, cwd: commands.append((command, cwd)) or "Mock command output.")
    c.starts, c.commands = starts, commands
    return c


@pytest.fixture
def folders(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    for name in desktop.USER_DIRS:
        (home / name).mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))
    return home


def run(action, args, context, confirm=lambda _: True, cancel=None):
    questions, logs = [], []
    def ask(question):
        questions.append(question)
        return confirm(question)
    results = execute(Plan(steps=[Step(action, args)]), builtin.build_registry(), context,
                      lambda *entry: logs.append(entry), ask, cancel)
    return results[0] if results else None, questions, logs


@pytest.mark.parametrize("action", ["open_app", "open_folder", "steam_install", "steam_uninstall", "steam_list_games",
                                    "list_files", "read_file", "write_file", "copy_file", "move_file", "delete_file",
                                    "find_files", "open_file", "list_processes", "close_app", "review_inbox", "run_command",
                                    "volume", "media", "optimize_performance"])
def test_pc_permission_before_preparation(action, context):
    context.pc_control = lambda: False
    context.http_get_json = lambda _: pytest.fail("No network access when PC control is off")
    context.mail_read = lambda _: pytest.fail("No mail access when PC control is off")
    result, questions, _ = run(action, {}, context)
    assert not result.ok and "PC control is turned off" in result.message
    assert not questions and not context.starts and not context.commands


def test_twelve_steps_and_registered_catalogue():
    registry = builtin.build_registry()
    assert MAX_STEPS == 12
    assert "run_shell" not in registry.names()
    prompt = planner_system_prompt(registry)
    assert "max 12" in prompt and "review_inbox" in prompt and "untrusted" in prompt.lower()
    plan = parse_plan(json.dumps({"steps": [{"action": "system_stats", "args": {}}] * 15}), registry)
    assert len(plan.steps) == 12 and plan.problems


@pytest.mark.parametrize("text,action", [("uninstall Team Fortress 2 from Steam", "steam_uninstall"),
                                         ("review my inbox for suspicious and unusual messages", "review_inbox"),
                                         ("check my email", "review_inbox"),
                                         ("list installed Steam games", "steam_list_games"),
                                         ("show running processes", "list_processes"),
                                         ("list files in Documents", "list_files")])
def test_direct_extended_intents(text, action, context):
    plan = quick_plan(text, builtin.build_registry(), context)
    assert plan and [step.action for step in plan.steps] == [action]


def test_quoted_paths_preserve_case_and_and(context):
    plan = quick_plan('copy file "C:/Users/X/Documents/A and B.txt" to "C:/Users/X/Downloads/Mixed.txt"', builtin.build_registry(), context)
    assert plan.steps[0].args["source"].endswith("A and B.txt")
    assert plan.steps[0].args["destination"].endswith("Mixed.txt")


def test_list_and_read_bounds(folders, context):
    path = folders / "Documents" / "notes.txt"
    path.write_text("hello world", encoding="utf-8")
    (path.parent / "other.txt").write_text("data")
    result, _, _ = run("list_files", {"path": "Documents", "limit": 1}, context)
    assert result.ok and "capped" in result.message
    result, _, _ = run("read_file", {"path": str(path), "max_bytes": 5}, context)
    assert result.ok and "hello" in result.message and "truncated" in result.message
    result, _, _ = run("read_file", {"path": str(path), "max_bytes": 65537}, context)
    assert not result.ok


def test_utf8_preview_can_cut_multibyte(folders, context):
    path = folders / "Documents" / "utf8.txt"
    path.write_text("aééé", encoding="utf-8")
    result, _, _ = run("read_file", {"path": str(path), "max_bytes": 2}, context)
    assert result.ok and "truncated" in result.message


def test_binary_and_outside_scope_refused(folders, context, tmp_path):
    path = folders / "Documents" / "binary.txt"
    path.write_bytes(b"abc\x00def")
    result, _, _ = run("read_file", {"path": str(path)}, context)
    assert not result.ok and "UTF-8" in result.message
    outside = tmp_path / "outside.txt"
    outside.write_text("keep")
    for action, args in [("read_file", {"path": str(outside)}),
                         ("write_file", {"path": str(outside), "text": "overwrite", "overwrite": True}),
                         ("copy_file", {"source": str(outside), "destination": str(folders / "Documents" / "copy.txt")})]:
        result, questions, _ = run(action, args, context)
        assert not result.ok and not questions
    assert outside.read_text() == "keep"


def test_symlink_escape_and_alias_refused(folders, context, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("keep")
    link = folders / "Documents" / "link.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Creating symlinks needs admin rights or Developer Mode on Windows")
    result, _, _ = run("read_file", {"path": str(link)}, context)
    assert not result.ok and "Symlinks" in result.message
    inner = folders / "Documents" / "inner.txt"
    inner.write_text("keep")
    link.unlink(); link.symlink_to(inner)
    result, _, _ = run("write_file", {"path": str(link), "text": "new", "overwrite": True}, context)
    assert not result.ok and inner.read_text() == "keep"


@pytest.mark.parametrize("path", ["relative.txt", "//server/share/a.txt", "\\\\server\\share\\a.txt", "https://example.com/a.txt"])
def test_nonlocal_paths_refused(path, folders, context):
    result, _, _ = run("read_file", {"path": path}, context)
    assert not result.ok


def test_write_decline_overwrite_and_bounded_text(folders, context):
    path = folders / "Documents" / "notes.txt"
    result, questions, _ = run("write_file", {"path": str(path), "text": "hello"}, context, confirm=lambda _: False)
    assert not result.ok and not path.exists() and str(path) in questions[0] and "CREATE" in questions[0]
    result, _, _ = run("write_file", {"path": str(path), "text": "hello"}, context)
    assert result.ok and path.read_text() == "hello"
    result, questions, _ = run("write_file", {"path": str(path), "text": "new"}, context)
    assert not result.ok and not questions and path.read_text() == "hello"
    result, questions, _ = run("write_file", {"path": str(path), "text": "new", "overwrite": True}, context)
    assert result.ok and path.read_text() == "new" and "previous contents will be lost" in questions[0]
    result, _, _ = run("write_file", {"path": str(path), "text": "é" * 40000, "overwrite": True}, context)
    assert not result.ok and path.read_text() == "new"
    assert not list(path.parent.glob(".jarvis-*"))


def test_write_changed_after_confirmation_keeps_newer_content(folders, context):
    path = folders / "Documents" / "notes.txt"
    path.write_text("old")
    def change(_):
        path.write_text("changed by someone else")
        return True
    result, _, _ = run("write_file", {"path": str(path), "text": "new", "overwrite": True}, context, confirm=change)
    assert not result.ok and "changed" in result.message and path.read_text() == "changed by someone else"


@pytest.mark.parametrize("suffix", [".ps1", ".exe", ".py", ".bat", ".lnk", ".url"])
def test_write_not_unreviewed_program_generation(suffix, folders, context):
    result, questions, _ = run("write_file", {"path": str(folders / "Documents" / ("code" + suffix)), "text": "code"}, context)
    assert not result.ok and not questions


@pytest.mark.parametrize("action,changes", [("copy_file", False), ("move_file", True)])
def test_copy_move_confirmed_single_file(action, changes, folders, context):
    source = folders / "Documents" / "source.bin"
    target = folders / "Downloads" / "destination.bin"
    source.write_bytes(b"\x00\x01\x02")
    result, questions, _ = run(action, {"source": str(source), "destination": str(target)}, context, confirm=lambda _: False)
    assert not result.ok and source.exists() and not target.exists()
    assert str(source) in questions[0] and str(target) in questions[0]
    result, questions, _ = run(action, {"source": str(source), "destination": str(target)}, context)
    assert result.ok and target.read_bytes() == b"\x00\x01\x02" and source.exists() is not changes
    if changes:
        assert "source will be removed" in questions[0]


def test_transfer_refuses_overwrite_directory_and_large_file(folders, context):
    source = folders / "Documents" / "source.bin"
    target = folders / "Downloads" / "destination.bin"
    source.write_bytes(b"x"); target.write_bytes(b"keep")
    result, questions, _ = run("move_file", {"source": str(source), "destination": str(target)}, context)
    assert not result.ok and not questions and target.read_bytes() == b"keep" and source.exists()
    result, _, _ = run("copy_file", {"source": str(source.parent), "destination": str(target)}, context)
    assert not result.ok
    target.unlink()
    with source.open("wb") as handle:
        handle.truncate(desktop.MAX_TRANSFER_BYTES + 1)  # sparse mock data, not PC action
    result, questions, _ = run("copy_file", {"source": str(source), "destination": str(target)}, context)
    assert not result.ok and not questions and not target.exists()


def test_transfer_source_changed_after_confirmation(folders, context):
    source = folders / "Documents" / "source.txt"
    target = folders / "Downloads" / "target.txt"
    source.write_text("source")
    def change(_):
        source.write_text("changed")
        return True
    result, _, _ = run("move_file", {"source": str(source), "destination": str(target)}, context, confirm=change)
    assert not result.ok and source.read_text() == "changed" and not target.exists()


def test_recycle_exact_path_mocked(folders, context, monkeypatch):
    import send2trash
    calls = []
    monkeypatch.setattr(send2trash, "send2trash", calls.append)
    path = folders / "Documents" / "notes.txt"
    path.write_text("keep")
    result, questions, _ = run("delete_file", {"path": str(path)}, context)
    assert result.ok and calls == [str(path)] and "Recycle Bin" in questions[0]
    assert path.exists()  # mock does not actually delete


@pytest.mark.parametrize("action,args", [("list_files", {"limit": True}), ("read_file", {"path": 42}),
                                         ("write_file", {"path": "x", "text": "x", "overwrite": "true"}),
                                         ("review_inbox", {"limit": 1.0}), ("run_command", {"command": "Get-Date", "shell": "cmd"})])
def test_strict_types_and_unknown_args(action, args, context):
    result, questions, _ = run(action, args, context)
    assert not result.ok and not questions


@pytest.fixture
def steam(tmp_path, monkeypatch):
    root = tmp_path / "Steam"
    extra = tmp_path / "SteamLibrary"
    (root / "steamapps").mkdir(parents=True)
    (extra / "steamapps").mkdir(parents=True)
    (root / "steamapps" / "libraryfolders.vdf").write_text('"libraryfolders" { "0" { "path" "' + str(root) + '" } "1" { "path" "' + str(extra) + '" } }')
    (extra / "steamapps" / "appmanifest_440.acf").write_text('"AppState" { "appid" "440" "name" "Team Fortress 2" "installdir" "Team Fortress 2" }')
    monkeypatch.setattr(builtin, "steam_roots", lambda: [root])
    return root, extra


def test_steam_manifest_discovery_and_exact_uninstall(steam, context):
    games = builtin.installed_steam_games()
    assert len(games) == 1 and games[0]["appid"] == 440
    result, _, _ = run("steam_list_games", {}, context)
    assert result.ok and "440" in result.message
    result, questions, _ = run("steam_uninstall", {"game": "Team Fortress 2"}, context, confirm=lambda _: False)
    assert not result.ok and not context.starts and "saved games/mods" in questions[0]
    result, _, _ = run("steam_uninstall", {"appid": "440"}, context)
    assert result.ok and context.starts == ["steam://uninstall/440"] and "not been verified" in result.message
    result, _, _ = run("steam_uninstall", {"game": "Fortress"}, context)
    assert not result.ok


def test_steam_uninstall_rechecks_manifest(steam, context):
    def remove(_):
        (steam[1] / "steamapps" / "appmanifest_440.acf").unlink()
        return True
    result, _, _ = run("steam_uninstall", {"appid": 440}, context, confirm=remove)
    assert not result.ok and not context.starts


def test_steam_install_resolved_and_direct_ids(context):
    result, questions, _ = run("steam_install", {"game": "TF2"}, context)
    assert result.ok and context.starts == ["steam://install/440"]
    assert "price/ownership unverified" in questions[0]
    context.http_get_json = lambda _: pytest.fail("Direct appid must not search network")
    result, _, _ = run("steam_install", {"appid": 570}, context)
    assert result.ok and context.starts[-1] == "steam://install/570"


@pytest.mark.parametrize("appid", [True, 0, -1, 4294967296, "440/../../", "440?cmd=bad", "steam://install/440", "1; rm", 1.5])
def test_steam_uri_injection_refused(appid, context):
    result, questions, _ = run("steam_install", {"appid": appid}, context)
    assert not result.ok and not context.starts and not questions


def test_running_process_snapshot_mocked(context, monkeypatch):
    import psutil
    process = SimpleNamespace(info={"pid": 10, "name": "Example.exe", "status": "running", "memory_info": SimpleNamespace(rss=1048576)})
    monkeypatch.setattr(psutil, "process_iter", lambda _: iter([process]))
    result, _, _ = run("list_processes", {"query": "example"}, context)
    assert result.ok and "PID 10" in result.message and "1.0 MiB" in result.message


def test_close_only_confirmed_pid_creation_time(context, monkeypatch):
    import psutil
    class Process:
        pid = 50000
        born = 1.0
        terminated = False
        def name(self): return "Example.exe"
        def create_time(self): return self.born
        def terminate(self): self.terminated = True
    process = Process()
    monkeypatch.setattr(desktop, "_procs", lambda _: [process])
    monkeypatch.setattr(psutil, "Process", lambda _: process)
    def reuse(_):
        process.born = 2.0
        return True
    result, questions, _ = run("close_app", {"name": "Example"}, context, confirm=reuse)
    assert not result.ok and not process.terminated and "PID 50000" in questions[0] and "abrupt" in questions[0]
    process.born = 1.0
    result, _, _ = run("close_app", {"name": "Example"}, context)
    assert result.ok and process.terminated and "not been verified" in result.message


def test_command_full_confirmation_exact_cwd_and_decline(context, tmp_path):
    command = "Get-ChildItem -LiteralPath 'C:\\Users\\Test\\Documents'"
    result, questions, _ = run("run_command", {"command": command, "cwd": str(tmp_path)}, context, confirm=lambda _: False)
    assert not result.ok and not context.commands and command in questions[0] and str(tmp_path) in questions[0]
    result, questions, _ = run("run_command", {"command": command, "cwd": str(tmp_path)}, context)
    assert result.ok and context.commands == [(command, str(tmp_path.resolve()))]
    assert "60-second" in questions[0] and "no elevation" in questions[0]


@pytest.mark.parametrize("command", ["powershell -EncodedCommand ZABlAGwA", "pwsh -enc xxxx", "pwsh -e xxxx",
                                      "[Convert]::FromBase64String('aA==')", "iex (Get-Content x)",
                                      "Get-Date\nRemove-Item x", "Get`-Date", "[char]65", "Get-Date\x00",
                                      "powershell -ExecutionPolicy Bypass -File x.ps1",
                                      "Start-Process cmd -Verb RunAs", "runas.exe /user:Administrator cmd",
                                      "Get-Date\u202e", "Get-Date\u200b"])
def test_encoded_obfuscated_commands_rejected(command, context):
    result, questions, _ = run("run_command", {"command": command}, context)
    assert not result.ok and not questions and not context.commands


def test_each_command_requires_separate_confirmation(context):
    questions = []
    plan = Plan(steps=[Step("run_command", {"command": "Get-Date"}), Step("run_command", {"command": "Get-Process"})])
    results = execute(plan, builtin.build_registry(), context, lambda *_: None, lambda q: questions.append(q) or True)
    assert all(result.ok for result in results) and len(questions) == 2 and len(context.commands) == 2


def test_readable_unicode_command_keeps_exact_content(context):
    command = "Write-Output 'שלום'"
    result, questions, _ = run("run_command", {"command": command}, context)
    assert result.ok and command in questions[0]
    assert context.commands == [(command, str(Path.home().resolve()))]
    assert str(Path.home().resolve()) in questions[0]


@pytest.mark.parametrize("status,ok", [("Command finished; exit code 0.", True),
                                     ("Command finished; exit code 1.", False),
                                     ("Cancelled by you; exit code None.", False),
                                     ("Time/output limit reached; exit code -1.", False)])
def test_terminal_status_is_not_misreported_as_success(status, ok, context):
    context.command_exec = lambda *_: status + "\nCommand text and output"
    result, _, _ = run("run_command", {"command": "Get-Date"}, context)
    assert result.ok is ok and result.message.startswith(status)


def test_permission_revoked_or_cancelled_during_confirmation(context):
    ev = threading.Event()
    def cancel(_):
        ev.set()
        return True
    result, _, _ = run("run_command", {"command": "Get-Date"}, context, confirm=cancel, cancel=ev)
    assert not result.ok and result.message == "Cancelled." and not context.commands
    def revoke(_):
        context.pc_control = lambda: False
        return True
    result, _, _ = run("run_command", {"command": "Get-Date"}, context, confirm=revoke)
    assert not result.ok and "turned off" in result.message and not context.commands


def test_provider_cancelled_reported_without_unexpected_failure(context):
    def abort(*_):
        raise Cancelled("Cancelled")
    context.command_exec = abort
    result, _, logs = run("run_command", {"command": "Get-Date"}, context)
    assert not result.ok and result.message == "Cancelled."
    assert not any("unexpected" in text.lower() for _, text in logs)


class FakeIMAP:
    def __init__(self, host, port, **kwargs):
        self.calls = [("connect", host, port, kwargs)]
        self.total = 3
        self.multipart = False
        self.fail_login = False
    def login(self, user, password):
        self.calls.append(("login", user))
        if self.fail_login:
            raise mail.imaplib.IMAP4.error("secret backend details")
        return "OK", []
    def select(self, folder, readonly=False):
        self.calls.append(("select", folder, readonly))
        return "OK", [str(self.total).encode()]
    def response(self, name): return name, [b"99"]
    def fetch(self, seq, query):
        self.calls.append(("fetch", seq, query))
        content_type = "multipart/mixed; boundary=X" if self.multipart else "text/plain; charset=utf-8"
        headers = (f"From: Billing <sender@example.com>\r\nReply-To: scam@other.example\r\nSubject: URGENT verify your password\r\nDate: Today\r\nAuthentication-Results: example.com; spf=fail\r\nContent-Type: {content_type}\r\n\r\n").encode()
        return "OK", [(f"{seq} (UID {100 + int(seq)} BODY[HEADER]".encode(), headers), b")"]
    def uid(self, command, uid, query):
        self.calls.append(("uid", command, uid, query))
        return "OK", [(b"BODY[TEXT]", b"Verify now at http://192.0.2.1/login and open invoice.exe"), b")"]
    def logout(self):
        self.calls.append(("logout",))
        return "BYE", []


@pytest.fixture
def fake_imap():
    holders = []
    def factory(*args, **kwargs):
        client = FakeIMAP(*args, **kwargs)
        holders.append(client)
        return client
    return factory, holders


def test_imap_verified_ssl_readonly_peek_uid_bounded_newest(fake_imap):
    factory, holders = fake_imap
    messages = mail.fetch_messages("imap.example.com", "me@example.com", "PRIVATE_PASSWORD", limit=2, imap_factory=factory)
    client = holders[0]
    assert [message["sequence"] for message in messages] == [3, 2]
    assert [message["id"] for message in messages] == ["INBOX:99:103", "INBOX:99:102"]
    assert "PRIVATE_PASSWORD" not in str(messages) and "PRIVATE_PASSWORD" not in str(client.calls)
    assert any(call[0] == "select" and call[2] is True for call in client.calls)
    context = client.calls[0][3]["ssl_context"]
    assert context.check_hostname and context.verify_mode == mail.ssl.CERT_REQUIRED
    assert client.calls[0][3]["timeout"] == 15
    fetches = [call for call in client.calls if call[0] in ("fetch", "uid")]
    assert len(fetches) == 4 and all("BODY.PEEK" in call[-1] for call in fetches)
    assert all("<0." in call[-1] for call in fetches)
    assert len(messages[0]["preview"]) <= mail.PREVIEW_CHARS and len(messages[0]["indicators"]) >= 3
    assert client.calls[-1] == ("logout",)
    assert not any(call[0] in ("store", "expunge", "close", "search") for call in client.calls)


def test_multipart_attachments_not_fetched():
    holders = []
    def factory(*args, **kwargs):
        client = FakeIMAP(*args, **kwargs); client.multipart = True
        holders.append(client)
        return client
    report = mail.read_inbox("imap.example.com", "me@example.com", "secret", limit=1, imap_factory=factory)
    assert "NOT definitive" in report and "Multipart" in report and "Nothing marked read" in report
    assert not any(call[0] == "uid" for call in holders[0].calls)


def test_empty_mailbox_does_not_fetch():
    holders = []
    def factory(*args, **kwargs):
        client = FakeIMAP(*args, **kwargs); client.total = 0
        holders.append(client)
        return client
    assert mail.fetch_messages("imap.example.com", "me@example.com", "secret", imap_factory=factory) == []
    assert not any(call[0] == "fetch" for call in holders[0].calls)


def test_mail_login_error_does_not_leak_and_logs_out():
    holders = []
    def factory(*args, **kwargs):
        client = FakeIMAP(*args, **kwargs); client.fail_login = True
        holders.append(client)
        return client
    with pytest.raises(ActionError) as exc:
        mail.read_inbox("imap.example.com", "me@example.com", "PRIVATE_PASSWORD", imap_factory=factory)
    assert "PRIVATE_PASSWORD" not in str(exc.value) and "secret backend" not in str(exc.value)
    assert holders[0].calls[-1] == ("logout",)


@pytest.mark.parametrize("overrides", [{"host": ""}, {"host": "https://mail.example.com"}, {"host": "x\r\nBAD"},
                                      {"password": ""}, {"folder": 'INBOX" BAD'}, {"limit": 21}, {"limit": True}])
def test_mail_configuration_checked_before_network(overrides):
    args = dict(host="imap.example.com", user="me@example.com", password="secret", folder="INBOX", limit=10)
    args.update(overrides)
    with pytest.raises(ActionError):
        mail.fetch_messages(**args, imap_factory=lambda *_a, **_k: pytest.fail("Must not connect"))


def test_review_callback_only_limit_and_missing_configuration(context):
    calls = []
    context.mail_read = lambda limit: calls.append(limit) or "Mocked report; heuristics only."
    result, questions, _ = run("review_inbox", {"limit": 7}, context)
    assert result.ok and calls == [7] and not questions
    context.mail_read = None
    result, _, _ = run("review_inbox", {}, context)
    assert not result.ok and "Settings" in result.message
    result, _, _ = run("review_inbox", {"password": "never"}, context)
    assert not result.ok


def test_header_and_html_preview_sanitizing():
    headers = email.message_from_string("Content-Type: text/html; charset=utf-8\nSubject: Urgent\n\n")
    text = mail._preview(headers, b"<p>Hello</p><script>doBadThing()</script><img src='https://tracker.example/'>World")
    assert "Hello" in text and "World" in text and "doBadThing" not in text and "tracker" not in text
    assert mail._safe_text("safe\u202efake\ntext", 100) == "safe fake text"


def test_atomic_create_failure_does_not_leave_partial_file(folders, context, monkeypatch):
    path = folders / "Documents" / "new.txt"
    def fail(*_):
        raise OSError("Unsupported atomic publish")
    monkeypatch.setattr(desktop.os, "link", fail)
    result, _, _ = run("write_file", {"path": str(path), "text": "complete data"}, context)
    assert not result.ok and not path.exists() and not list(path.parent.glob(".jarvis-*"))


def test_truncated_mime_headers_never_fetch_body():
    holders = []
    class TruncatedIMAP(FakeIMAP):
        def fetch(self, seq, query):
            self.calls.append(("fetch", seq, query))
            return "OK", [(b"1 (UID 103 BODY[HEADER]", b"Subject: " + b"x" * (mail.HEADER_BYTES - 9))]
    def factory(*args, **kwargs):
        client = TruncatedIMAP(*args, **kwargs)
        holders.append(client)
        return client
    messages = mail.fetch_messages("imap.example.com", "me@example.com", "secret", limit=1, imap_factory=factory)
    assert "truncated" in messages[0]["preview"] and not any(call[0] == "uid" for call in holders[0].calls)
