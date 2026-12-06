from __future__ import annotations

import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

import pytest

from jarvis.system import project_assistant as assistant


@pytest.fixture
def project(tmp_path, monkeypatch):
    # Keep inner mini-project runs deterministic without changing the production
    # runner's default plugin behavior (tested separately below).
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    return tmp_path


def test_resolve_explicit_directory_and_reject_missing_blank_file(tmp_path):
    assert assistant.resolve_project(tmp_path) == tmp_path.resolve()
    assert assistant.resolve_project(str(tmp_path)) == tmp_path.resolve()
    file = tmp_path / "file.py"
    file.write_text("pass\n")
    for invalid in ("", "  ", None, tmp_path / "absent", file):
        with pytest.raises(ValueError):
            assistant.resolve_project(invalid)


def test_scan_exclusions_and_no_source_contents(tmp_path):
    included = tmp_path / "src"
    included.mkdir()
    (included / "main.py").write_text("DO_NOT_READ_THIS_CONTENT = 123\n")
    (tmp_path / "pyproject.toml").write_text("[tool.pytest.ini_options]\n")
    dirs = (".git", ".venv", "venv", "node_modules", "__pycache__", ".cache", "cache", "build", "dist", ".ssh")
    for name in dirs:
        folder = tmp_path / name
        folder.mkdir()
        (folder / "hidden.py").write_text("HIDDEN_VALUE\n")
    for name in (".env", ".env.example", "credentials.json", "secrets.py", "my_passwords.txt", "server.pem", ".netrc"):
        (tmp_path / name).write_text("VERY_SECRET\n")
    text = assistant.scan_project(tmp_path)
    assert "src/" in text and "main.py" in text and "pyproject.toml" in text
    for name in (*dirs, ".env", ".env.example", "credentials.json", "secrets.py", "my_passwords.txt", "server.pem", ".netrc"):
        assert name not in text.split("Shown:")[0]
    assert "DO_NOT_READ_THIS_CONTENT" not in text
    assert "VERY_SECRET" not in text and "hidden.py" not in text
    assert "Source content included: 0 bytes" in text
    assert "No files uploaded" in text and "Truncated: no" in text


def test_scan_skips_file_and_directory_symlinks(tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-outside")
    outside.mkdir()
    (outside / "escape.py").write_text("SECRET_OUTSIDE\n")
    try:
        (tmp_path / "linked.py").symlink_to(outside / "escape.py")
        (tmp_path / "linked_dir").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks require privileges on this platform")
    text = assistant.scan_project(tmp_path)
    assert "linked.py" not in text and "linked_dir" not in text
    assert "escape.py" not in text


def test_scan_bounds_wide_and_deep_tree(tmp_path, monkeypatch):
    monkeypatch.setattr(assistant, "MAX_TREE_ENTRIES", 6)
    monkeypatch.setattr(assistant, "MAX_SCAN_INSPECTED", 20)
    for number in range(30):
        (tmp_path / f"file_{number:02}.py").write_text("pass\n")
    text = assistant.scan_project(tmp_path)
    assert "Shown: 6 files" in text
    assert "inspected: 20" in text
    assert "Truncated: yes" in text
    assert len(text) <= assistant.MAX_TREE_CHARS
    deep = tmp_path / "deep"
    deep.mkdir()
    (deep / "one" / "two").mkdir(parents=True)
    (deep / "one" / "two" / "too_deep.py").write_text("pass\n")
    monkeypatch.setattr(assistant, "MAX_TREE_DEPTH", 2)
    assert "depth limit" in assistant.scan_project(deep)
    assert "too_deep.py" not in assistant.scan_project(deep)


def test_scan_character_bound_and_control_character_filename(tmp_path):
    if os.name == "nt":
        pytest.skip("Windows disallows newline characters in filenames")
    (tmp_path / "line\nbreak.py").write_text("pass\n")
    for number in range(120):
        (tmp_path / (f"file_{number:03}_" + "x" * 190 + ".py")).write_text("pass\n")
    text = assistant.scan_project(tmp_path)
    assert "line\nbreak.py" not in text
    assert len(text) <= assistant.MAX_TREE_CHARS
    assert "character limit" in text


def test_actual_passing_project(project):
    (project / "test_good.py").write_text("def test_sum():\n    assert 1 + 1 == 2\n")
    report = assistant.run_project_tests(project, timeout=20)
    assert isinstance(report, assistant.TestReport)
    assert report.ok and report.status == "passed" and report.returncode == 0
    assert "1 passed" in report.text
    assert report.failure_locations == []
    assert report.source_files == [] and report.source_bytes == 0
    assert report.command[1:] == ("-m", "pytest", "-q", "--tb=short")
    assert "No files uploaded" in report.text


def test_actual_failing_project_has_file_line_summary_and_excerpt(project):
    (project / "test_failure.py").write_text("def test_bad():\n    value = 3\n    assert value == 4\n")
    report = assistant.run_project_tests(str(project), timeout=20)
    assert not report.ok and report.status == "failed" and report.returncode == 1
    assert "test_failure.py:3" in report.failure_locations
    assert "- test_failure.py:3" in report.text
    assert report.source_files == ["test_failure.py"]
    assert "    3:     assert value == 4" in report.text
    assert 0 < report.source_bytes <= assistant.MAX_SOURCE_BYTES
    assert "1 failed" in report.text


def test_actual_no_tests_is_not_success(project):
    report = assistant.run_project_tests(project, timeout=20)
    assert not report.ok and report.status == "no_tests" and report.returncode == 5
    assert "No tests were collected" in report.text


def test_actual_multiple_failures_are_each_reported(project):
    (project / "test_a.py").write_text("def test_a():\n    assert False\n")
    (project / "test_b.py").write_text("def test_b():\n    assert False\n")
    report = assistant.run_project_tests(project, timeout=20)
    assert set(report.failure_locations) == {"test_a.py:2", "test_b.py:2"}
    assert "2 failed" in report.text


def test_actual_pytest_output_and_source_obvious_secrets_redacted(project, monkeypatch):
    monkeypatch.setenv("EXAMPLE_API_KEY", "environment-private-value-abc")
    (project / "test_redaction.py").write_text(
        "def test_bad():\n"
        "    password = 'source-private-value-xyz'\n"
        "    print('EXAMPLE_API_KEY=' + __import__('os').environ['EXAMPLE_API_KEY'])\n"
        "    assert False\n"
    )
    report = assistant.run_project_tests(project, timeout=20)
    assert not report.ok
    assert "source-private-value-xyz" not in report.text
    assert "environment-private-value-abc" not in report.text
    assert "[REDACTED]" in report.text


class FinishedHelper:
    """Stands in for helper commands (Windows `taskkill`) that subprocess.run starts via the patched Popen."""

    returncode = 0

    def __init__(self, argv):
        self.args = argv

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def communicate(self, input=None, timeout=None):
        return None, None

    def poll(self):
        return 0

    def wait(self, timeout=None):
        return 0

    def kill(self):
        pass


class StubProcess:
    """Popen test double which writes to the provided output file, never PIPE."""

    pid = 987654321

    def __init__(self, *, output=b"", code=0, running=False):
        self.output = output
        self.returncode = None if running else code
        self.killed = False
        self.kwargs = None
        self.argv = None
        self.helpers = []

    def spawn(self, argv, **kwargs):
        if argv and argv[0] == "taskkill":
            self.helpers.append(argv)
            return FinishedHelper(argv)
        self.argv, self.kwargs = argv, kwargs
        kwargs["stdout"].write(self.output)
        kwargs["stdout"].flush()
        return self

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        if self.returncode is None:
            raise subprocess.TimeoutExpired(self.argv, timeout)
        return self.returncode

    def kill(self):
        self.killed = True
        self.returncode = -9


@pytest.mark.parametrize("message", [b"/usr/bin/python: No module named pytest\n", b"No module named 'pytest'\n"])
def test_missing_pytest_report(tmp_path, monkeypatch, message):
    stub = StubProcess(output=message, code=1)
    monkeypatch.setattr(assistant.subprocess, "Popen", stub.spawn)
    report = assistant.run_project_tests(tmp_path)
    assert not report.ok and report.status == "missing_pytest" and report.returncode == 1
    assert "not installed" in report.text
    assert "nothing was installed automatically" in report.text


def test_fixed_argv_no_shell_and_plugin_environment_preserved(tmp_path, monkeypatch):
    monkeypatch.delenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", raising=False)
    monkeypatch.setenv("PYTEST_ADDOPTS", "--strict-markers")
    monkeypatch.setenv("PYTEST_PLUGINS", "project_plugin")
    stub = StubProcess()
    monkeypatch.setattr(assistant.subprocess, "Popen", stub.spawn)
    report = assistant.run_project_tests(tmp_path)
    assert report.ok
    assert stub.argv == [sys.executable, "-m", "pytest", "-q", "--tb=short"]
    assert stub.kwargs["cwd"] == tmp_path.resolve()
    assert stub.kwargs["shell"] is False
    assert stub.kwargs["stdin"] == subprocess.DEVNULL
    assert stub.kwargs["stderr"] == subprocess.STDOUT
    assert stub.kwargs["stdout"] != subprocess.PIPE
    assert "PYTEST_DISABLE_PLUGIN_AUTOLOAD" not in stub.kwargs["env"]
    assert stub.kwargs["env"]["PYTEST_ADDOPTS"] == "--strict-markers"
    assert stub.kwargs["env"]["PYTEST_PLUGINS"] == "project_plugin"
    if os.name != "nt":
        assert stub.kwargs["start_new_session"] is True


@pytest.mark.parametrize("windows", [False, True])
def test_project_venv_interpreter_selection(tmp_path, monkeypatch, windows):
    monkeypatch.setattr(assistant, "_WINDOWS", windows)
    native = tmp_path / ".venv" / ("Scripts/python.exe" if windows else "bin/python")
    other = tmp_path / ".venv" / ("bin/python" if windows else "Scripts/python.exe")
    assert assistant._project_python(tmp_path) == sys.executable
    other.parent.mkdir(parents=True)
    other.write_bytes(b"placeholder")
    assert assistant._project_python(tmp_path) == str(other)
    native.parent.mkdir(parents=True, exist_ok=True)
    native.write_bytes(b"placeholder")
    assert assistant._project_python(tmp_path) == str(native)


def test_run_uses_project_interpreter_without_resolving_venv_symlink(tmp_path, monkeypatch):
    python = tmp_path / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text("placeholder")
    monkeypatch.setattr(assistant, "_WINDOWS", False)
    # The POSIX process-group cleanup (os.killpg, SIGKILL) does not exist on Windows; it is tested separately.
    monkeypatch.setattr(assistant, "_stop_process_tree", lambda *args, **kwargs: None)
    stub = StubProcess()
    monkeypatch.setattr(assistant.subprocess, "Popen", stub.spawn)
    assert assistant.run_project_tests(tmp_path).command[0] == str(python)
    assert stub.argv[0] == str(python)


def test_pre_cancel_never_starts_a_subprocess(tmp_path, monkeypatch):
    cancel = threading.Event()
    cancel.set()
    monkeypatch.setattr(assistant.subprocess, "Popen", lambda *a, **k: pytest.fail("must not start"))
    report = assistant.run_project_tests(tmp_path, cancel=cancel)
    assert not report.ok and report.status == "cancelled" and report.returncode is None
    assert "before starting" in report.text


def test_running_cancellation_stops_tree(tmp_path, monkeypatch):
    cancel = threading.Event()
    stub = StubProcess(running=True)
    def spawn(*args, **kwargs):
        cancel.set()
        return stub.spawn(*args, **kwargs)
    monkeypatch.setattr(assistant.subprocess, "Popen", spawn)
    report = assistant.run_project_tests(tmp_path, cancel=cancel)
    assert not report.ok and report.status == "cancelled"
    assert stub.killed and report.returncode == -9


def test_timeout_without_real_waiting(tmp_path, monkeypatch):
    stub = StubProcess(running=True)
    monkeypatch.setattr(assistant.subprocess, "Popen", stub.spawn)
    clock = iter([0, 2])
    monkeypatch.setattr(assistant.time, "monotonic", lambda: next(clock))
    report = assistant.run_project_tests(tmp_path, timeout=1)
    assert report.status == "timed_out" and not report.ok
    assert stub.killed


@pytest.mark.parametrize("value", [0, -1, True, 1.5, None])
def test_timeout_validation(tmp_path, value):
    with pytest.raises(ValueError):
        assistant.run_project_tests(tmp_path, timeout=value)


def test_spawn_failure_is_reported(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("cannot execute selected Python")
    monkeypatch.setattr(assistant.subprocess, "Popen", fail)
    report = assistant.run_project_tests(tmp_path)
    assert not report.ok and report.status == "error" and report.returncode is None
    assert "cannot execute selected Python" in report.text


def test_output_size_stops_running_process_and_reads_bounded_head_tail(tmp_path, monkeypatch):
    monkeypatch.setattr(assistant, "MAX_CAPTURE_BYTES", 200)
    monkeypatch.setattr(assistant, "MAX_OUTPUT_BYTES", 80)
    stub = StubProcess(output=b"BEGIN\n" + b"x" * 500 + b"\nEND\n", running=True)
    monkeypatch.setattr(assistant.subprocess, "Popen", stub.spawn)
    report = assistant.run_project_tests(tmp_path)
    assert report.status == "output_limit" and report.output_truncated
    assert stub.killed
    assert "BEGIN" in report.text and "END" in report.text
    assert "OUTPUT MIDDLE OMITTED" in report.text
    assert "x" * 81 not in report.text


def test_source_excerpts_reject_traversal_absolute_outside_symlinks_and_secrets(tmp_path):
    outside = tmp_path.parent / (tmp_path.name + "-private.py")
    outside.write_text("OUTSIDE_SECRET_CONTENT\n")
    (tmp_path / "ok.py").write_text("SAFE_CONTENT\n")
    (tmp_path / "credentials.py").write_text("CREDENTIAL_CONTENT\n")
    (tmp_path / ".env.py").write_text("ENV_CONTENT\n")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "hidden.py").write_text("VENV_CONTENT\n")
    raw = f"../{outside.name}:1: error\n{outside}:1: error\ncredentials.py:1: error\n.env.py:1: error\n.venv/hidden.py:1: error\nok.py:1: error\n"
    try:
        (tmp_path / "link.py").symlink_to(outside)
        raw += "link.py:1: error\n"
    except OSError:
        pass
    report = assistant._report(tmp_path.resolve(), (sys.executable, "-m", "pytest", "-q", "--tb=short"),
                               "failed", 1, raw, len(raw), False, ())
    assert report.failure_locations == ["ok.py:1"]
    assert report.source_files == ["ok.py"]
    assert "SAFE_CONTENT" in report.text
    for secret in ("OUTSIDE_SECRET_CONTENT", "CREDENTIAL_CONTENT", "ENV_CONTENT", "VENV_CONTENT"):
        assert secret not in report.text


def test_source_limits_file_count_bytes_lines_and_bounded_read(tmp_path, monkeypatch):
    monkeypatch.setattr(assistant, "MAX_SOURCE_FILES", 2)
    monkeypatch.setattr(assistant, "MAX_SOURCE_BYTES", 250)
    monkeypatch.setattr(assistant, "MAX_SOURCE_READ_BYTES", 100)
    locations = []
    for number in range(4):
        file = tmp_path / f"source_{number}.py"
        file.write_text("x = '" + "a" * 1000 + "'\n")
        locations.append((file, 1))
    excerpt, files, used, truncated = assistant._excerpts(tmp_path, locations, ())
    assert len(files) <= 2 and used <= 250 and used == len(excerpt.encode("utf-8"))
    assert truncated and "a" * 101 not in excerpt
    beyond, _, _, truncated = assistant._excerpts(tmp_path, [(locations[0][0], 90000)], ())
    assert "outside bounded source prefix" in beyond and truncated


def test_parse_syntax_error_locations_and_ignore_ansi(tmp_path):
    (tmp_path / "bad.py").write_text("bad syntax\n")
    raw = f'\x1b[31m  File "{tmp_path / "bad.py"}", line 1\x1b[0m\n'
    cleaned = assistant._redact(raw, ())
    assert assistant._locations(tmp_path, cleaned) == [(tmp_path / "bad.py", 1)]
    assert "\x1b" not in cleaned


def test_windows_fallback_uses_fixed_taskkill_tree_command(monkeypatch):
    monkeypatch.setattr(assistant, "_WINDOWS", True)
    calls = []
    monkeypatch.setattr(assistant.subprocess, "run", lambda argv, **kwargs: calls.append((argv, kwargs)))
    stub = StubProcess(running=True)
    assistant._stop_process_tree(stub)
    assert calls[0][0] == ["taskkill", "/PID", str(stub.pid), "/T", "/F"]
    assert calls[0][1]["timeout"] == 2
    assert calls[0][1]["shell"] is False
    assert calls[0][1]["stdout"] == subprocess.DEVNULL
    assert stub.killed


def test_windows_job_terminates_descendants_without_taskkill(monkeypatch):
    monkeypatch.setattr(assistant, "_WINDOWS", True)
    calls = []
    class Kernel:
        def TerminateJobObject(self, handle, code):
            calls.append((handle, code))
    monkeypatch.setattr(assistant.subprocess, "run", lambda *a, **k: pytest.fail("job cleanup should not use taskkill"))
    stub = StubProcess(running=True)
    assistant._stop_process_tree(stub, (Kernel(), 456))
    assert calls == [(456, 1)]
    assert stub.killed


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals and killpg are not exposed on Windows")
def test_posix_process_group_termination_even_after_parent_exits(monkeypatch):
    monkeypatch.setattr(assistant, "_WINDOWS", False)
    signals = []
    monkeypatch.setattr(assistant.os, "killpg", lambda pid, sig: signals.append((pid, sig)))
    stub = StubProcess(code=0)
    assistant._stop_process_tree(stub)
    assert signals == [(stub.pid, signal.SIGTERM), (stub.pid, signal.SIGKILL)]


@pytest.mark.skipif(sys.platform != "linux", reason="real process group integration uses Linux /proc")
def test_actual_timeout_stops_stubborn_spawned_descendant(project):
    pidfile = project / "child.pid"
    (project / "test_slow.py").write_text(
        "import subprocess, sys, time\n"
        "from pathlib import Path\n"
        "def test_slow():\n"
        "    child = subprocess.Popen([sys.executable, '-c', "
        "'import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)'])\n"
        "    Path('child.pid').write_text(str(child.pid))\n"
        "    time.sleep(60)\n"
    )
    started = time.monotonic()
    report = assistant.run_project_tests(project, timeout=2)
    assert report.status == "timed_out" and not report.ok
    assert time.monotonic() - started < 5
    assert pidfile.exists(), report.text
    pid = int(pidfile.read_text())
    # Orphaned children may briefly be zombies until the sandbox's init reaps
    # them; a zombie is terminated, not a running leaked process.
    for _ in range(30):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text()
        except FileNotFoundError:
            break
        if stat.split(")", 1)[1].split()[0] == "Z":
            break
        time.sleep(0.05)
    else:
        os.kill(pid, signal.SIGKILL)
        pytest.fail("pytest descendant survived the timeout")


def test_actual_parametrized_failures_have_individual_file_line_summaries(project):
    (project / "test_repeat.py").write_text(
        "import pytest\n"
        "@pytest.mark.parametrize('number', [1, 2])\n"
        "def test_bad(number):\n"
        "    assert False\n"
    )
    report = assistant.run_project_tests(project, timeout=20)
    assert report.failure_locations == ["test_repeat.py:4"]
    assert "FAILED test_repeat.py::test_bad[1] -> test_repeat.py:4" in report.text
    assert "FAILED test_repeat.py::test_bad[2] -> test_repeat.py:4" in report.text


def test_multiline_redaction_preserves_source_line_numbers(tmp_path):
    source = (
        "KEY_DATA = '''-----BEGIN PRIVATE KEY-----\n"
        "private-body-that-must-not-leak\n"
        "-----END PRIVATE KEY-----'''\n"
        "assert False\n"
    )
    path = tmp_path / "main.py"
    path.write_text(source)
    redacted = assistant._redact(source, ())
    assert redacted.count("\n") == source.count("\n")
    assert "private-body-that-must-not-leak" not in redacted
    excerpt, _, _, _ = assistant._excerpts(tmp_path, [(path, 4)], ())
    assert "    4: assert False" in excerpt
    assert "private-body-that-must-not-leak" not in excerpt


def test_malformed_huge_line_numbers_do_not_break_reports(tmp_path):
    (tmp_path / "main.py").write_text("assert False\n")
    assert assistant._locations(tmp_path, "main.py:" + "9" * 5000 + ": failed\n") == []
    assert assistant._locations(tmp_path, 'File "main.py", line ' + "9" * 5000) == []


def test_source_byte_count_is_exact_across_multiple_files(tmp_path):
    paths = []
    for number in range(3):
        path = tmp_path / f"sample_{number}.py"
        path.write_text("assert False  # Unicode: שלום\n", encoding="utf-8")
        paths.append((path, 1))
    excerpt, files, used, truncated = assistant._excerpts(tmp_path, paths, ())
    assert len(files) == 3 and not truncated
    assert used == len(excerpt.encode("utf-8")) <= assistant.MAX_SOURCE_BYTES


def test_actual_live_cancellation_stops_tests_promptly(project):
    ready = project / "ready"
    (project / "test_wait.py").write_text(
        "import time\n"
        "from pathlib import Path\n"
        "def test_wait():\n"
        "    Path('ready').write_text('started')\n"
        "    time.sleep(60)\n"
    )
    cancel = threading.Event()
    done = threading.Event()
    observed = []
    def watch():
        while not done.wait(0.02):
            if ready.exists():
                observed.append(True)
                cancel.set()
                return
    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    started = time.monotonic()
    try:
        report = assistant.run_project_tests(project, cancel=cancel, timeout=5)
    finally:
        done.set()
        watcher.join(timeout=1)
    assert observed
    assert not report.ok and report.status == "cancelled"
    assert time.monotonic() - started < 4


@pytest.mark.skipif(sys.platform != "linux", reason="descendant liveness check uses Linux /proc")
def test_normal_exit_also_cleans_up_leaked_descendant(project):
    (project / "test_leak.py").write_text(
        "import subprocess, sys\n"
        "from pathlib import Path\n"
        "def test_leak():\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        "    Path('leaked.pid').write_text(str(child.pid))\n"
    )
    report = assistant.run_project_tests(project, timeout=10)
    assert report.ok
    pid = int((project / "leaked.pid").read_text())
    for _ in range(30):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text()
        except FileNotFoundError:
            break
        if stat.split(")", 1)[1].split()[0] == "Z":
            break
        time.sleep(0.05)
    else:
        os.kill(pid, signal.SIGKILL)
        pytest.fail("pytest descendant survived normal completion")
