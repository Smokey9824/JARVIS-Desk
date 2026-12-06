"""Local project inspection and explicitly approved pytest execution.

The caller must enforce PC-control permission and confirmation before running
pytest: tests, conftest.py and plugins execute arbitrary project code. This is
not a sandbox. No provider, network, Explorer, or upload calls are made here.
Scan results contain filenames only. Reports include bounded test output and
small, redacted excerpts from relevant project Python files; review before
sharing, since arbitrary output cannot be guaranteed to be free of secrets.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time


MAX_TREE_ENTRIES = 200
MAX_TREE_DEPTH = 5
MAX_SCAN_INSPECTED = 2000
MAX_TREE_CHARS = 16000
MAX_CAPTURE_BYTES = 2 * 1024 * 1024
MAX_OUTPUT_BYTES = 64 * 1024
MAX_FAILURE_LOCATIONS = 20
MAX_SOURCE_FILES = 5
MAX_SOURCE_READ_BYTES = 64 * 1024
MAX_SOURCE_BYTES = 12 * 1024
POLL_INTERVAL = 0.05
_WINDOWS = os.name == "nt"

_EXCLUDED_DIRS = frozenset({
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".cache",
    "cache", "caches", "build", "dist", ".tox", ".nox", "site-packages",
    ".ssh", ".aws", ".azure", ".gnupg", ".kube", ".terraform", ".docker",
})
_SECRET_NAME = re.compile(
    r"(?:^|[._-])(?:secrets?|credentials?|passwords?|passwd|tokens?|api[_-]?keys?|private[_-]?keys?)(?:[._-]|$)",
    re.IGNORECASE,
)
_SECRET_SUFFIXES = frozenset({".pem", ".key", ".p12", ".pfx", ".keystore", ".jks"})
_SECRET_FILENAMES = frozenset({
    ".netrc", ".pypirc", ".npmrc", ".dockercfg", "id_rsa", "id_ed25519", "id_dsa", "id_ecdsa",
    "service-account.json", "service_account.json", "serviceaccount.json", "auth.json", "oauth.json", "kubeconfig",
})
_ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\))")
_SECRET_ASSIGNMENT = re.compile(
    r"\b[\w.-]*(?:api[_-]?key|password|passwd|token|secret|credential)[\w.-]*\b[\"']?[ \t]*[:=][ \t]*[^\n]*",
    re.IGNORECASE,
)
_LOCATION = re.compile(r"^\s*(.+?\.pyw?):(\d{1,8})(?::|\s|$)", re.MULTILINE)
_FILE_LOCATION = re.compile(r'File [\"\'](.+?\.pyw?)[\"\'], line (\d{1,8})(?!\d)')


@dataclass
class TestReport:
    """A local report suitable for UI display or optional, user-approved sharing.

    ``status`` is passed/failed/no_tests/missing_pytest/cancelled/timed_out/
    output_limit/error. ``source_bytes`` counts the UTF-8 excerpt body, not
    metadata. ``failure_locations`` contains validated, root-relative file:line
    strings only. ``returncode`` is None if no subprocess could be started.
    """

    __test__ = False
    ok: bool
    text: str
    returncode: int | None
    failure_locations: list[str] = field(default_factory=list)
    status: str = "error"
    output_truncated: bool = False
    source_bytes: int = 0
    source_files: list[str] = field(default_factory=list)
    source_truncated: bool = False
    command: tuple[str, ...] = ()


def resolve_project(path: str | Path) -> Path:
    """Resolve only the supplied existing directory; never guess or open it.

    An explicitly supplied root symlink is resolved; symlinks *inside* that
    root are never traversed by inspection. Invalid paths raise ValueError.
    """
    if not isinstance(path, (str, Path)) or (isinstance(path, str) and not path.strip()):
        raise ValueError("Select an existing project directory explicitly.")
    try:
        root = Path(path).expanduser().resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as exc:
        raise ValueError("The selected project directory does not exist or is inaccessible.") from exc
    if not root.is_dir():
        raise ValueError("The selected project must be an existing directory, not a file.")
    return root


def _excluded(name: str) -> bool:
    lower = name.lower()
    return (
        lower in _EXCLUDED_DIRS
        or lower.startswith(".env")
        or lower in _SECRET_FILENAMES
        or Path(lower).suffix in _SECRET_SUFFIXES
        or bool(_SECRET_NAME.search(lower))
        or lower.endswith((".egg-info", ".cache"))
    )


def _display(value: str, limit: int = 400) -> str:
    # Filenames and process output must not inject terminal/control sequences.
    value = _ANSI.sub("", value)
    value = "".join(c if c.isprintable() else repr(c)[1:-1] for c in value)
    return value if len(value) <= limit else value[:limit] + "..."


def scan_project(path: str | Path) -> str:
    """Return a bounded tree; no file contents are opened, read, or uploaded."""
    root = resolve_project(path)
    lines: list[str] = []
    inspected = shown_files = shown_dirs = excluded = 0
    chars = 0
    reasons: set[str] = set()

    def walk(directory: Path, depth: int) -> None:
        nonlocal inspected, shown_files, shown_dirs, excluded, chars
        if depth >= MAX_TREE_DEPTH:
            reasons.add("depth limit")
            return
        entries = []
        try:
            with os.scandir(directory) as stream:
                for entry in stream:
                    if inspected >= MAX_SCAN_INSPECTED:
                        reasons.add("inspection limit")
                        break
                    inspected += 1
                    if entry.is_symlink() or _excluded(entry.name):
                        excluded += 1
                        continue
                    entries.append(entry)
        except OSError:
            reasons.add("inaccessible directory")
            return
        for entry in sorted(entries, key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.casefold())):
            if shown_files + shown_dirs >= MAX_TREE_ENTRIES:
                reasons.add("entry limit")
                break
            try:
                is_dir = entry.is_dir(follow_symlinks=False)
                if entry.is_symlink() or not (is_dir or entry.is_file(follow_symlinks=False)):
                    excluded += 1
                    continue
                line = "  " * depth + _display(entry.name) + ("/" if is_dir else "")
                if chars + len(line) + 1 > MAX_TREE_CHARS - 1600:
                    reasons.add("character limit")
                    break
                lines.append(line)
                chars += len(line) + 1
                if is_dir:
                    shown_dirs += 1
                    walk(Path(entry.path), depth + 1)
                else:
                    shown_files += 1
            except OSError:
                reasons.add("inaccessible entry")

    walk(root, 0)
    metadata = (
        f"Shown: {shown_files} files, {shown_dirs} directories; inspected: {inspected}; excluded: {excluded}.\n"
        f"Limits: {MAX_TREE_ENTRIES} entries, {MAX_TREE_DEPTH} levels, "
        f"{MAX_SCAN_INSPECTED} inspected entries, {MAX_TREE_CHARS} characters.\n"
        "Excluded: VCS, virtualenvs, node_modules, caches/build output, symlinks and sensitive filenames.\n"
        f"Truncated: {'yes (' + ', '.join(sorted(reasons)) + ')' if reasons else 'no'}.\n"
        "Source content included: 0 bytes. No files uploaded."
    )
    return f"Project: {_display(str(root), 900)}\nFile tree (relative to project):\n" + (
        "\n".join(lines) if lines else "(empty or all entries excluded)"
    ) + "\n\n" + metadata


def _project_python(root: Path) -> str:
    native = root / ".venv" / ("Scripts/python.exe" if _WINDOWS else "bin/python")
    other = root / ".venv" / ("bin/python" if _WINDOWS else "Scripts/python.exe")
    for candidate in (native, other):
        # Normal virtualenv interpreters are often symlinks: keep the venv path.
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _redact(text: str, secret_values: tuple[str, ...]) -> str:
    text = _ANSI.sub("", text).replace("\r\n", "\n")
    text = "".join(c for c in text if c.isprintable() or c in "\n\t")
    for value in secret_values:
        text = text.replace(value, "[REDACTED]" + "\n" * value.count("\n"))
    text = re.sub(r"-----BEGIN [^-]*PRIVATE KEY-----.*?(?:-----END [^-]*PRIVATE KEY-----|\Z)",
                  lambda m: "[REDACTED PRIVATE KEY]" + "\n" * m.group(0).count("\n"),
                  text, flags=re.DOTALL)
    text = _SECRET_ASSIGNMENT.sub(lambda m: m.group(0).split("=", 1)[0].split(":", 1)[0] + " = [REDACTED]", text)
    text = re.sub(r"\bBearer\s+\S+", "Bearer [REDACTED]", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,})",
                  "[REDACTED]", text)
    return text


def _safe_source(root: Path, name: str) -> Path | None:
    """Validate containment, every path component, symlinks and secret names."""
    try:
        path = Path(name.replace("\\", "/"))
        if ".." in path.parts:
            return None
        candidate = path if path.is_absolute() else root / path
        relative = candidate.relative_to(root)
        current = root
        for component in relative.parts:
            if _excluded(component):
                return None
            current /= component
            if current.is_symlink():
                return None
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
        if resolved.is_file() and resolved.suffix.lower() in {".py", ".pyw"}:
            return resolved
    except (OSError, RuntimeError, ValueError):
        pass
    return None


def _locations(root: Path, output: str) -> list[tuple[Path, int]]:
    matches = list(_LOCATION.finditer(output)) + list(_FILE_LOCATION.finditer(output))
    found: list[tuple[Path, int]] = []
    for match in sorted(matches, key=lambda m: m.start()):
        source = _safe_source(root, match.group(1).strip())
        number = int(match.group(2))
        item = (source, number)
        if source is not None and 0 < number <= 10_000_000 and item not in found:
            found.append(item)
            if len(found) >= MAX_FAILURE_LOCATIONS:
                break
    return found


def _failure_summary(root: Path, output: str, locations: list[tuple[Path, int]]) -> str:
    """Link each pytest summary node to its short-traceback section when possible."""
    headers = list(re.finditer(r"^_{3,}[ \t]+(.+?)[ \t]+_{3,}[ \t]*$", output, re.MULTILINE))
    sections: dict[str, tuple[Path, int]] = {}
    for index, header in enumerate(headers[:MAX_FAILURE_LOCATIONS]):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(output)
        frames = _locations(root, output[header.end():end])
        if frames:
            sections[header.group(1)] = frames[-1]
    summaries: list[str] = []
    for match in re.finditer(r"^(FAILED|ERROR)[ \t]+([^\n]+)$", output, re.MULTILINE):
        kind, detail = match.groups()
        node = detail.split(" - ", 1)[0].strip()
        case = node.split("::")[-1]
        location = sections.get(case)
        if location is None:
            location = next((loc for title, loc in sections.items() if title.endswith("." + case)), None)
        if location is not None:
            path, number = location
            label = f"{path.relative_to(root).as_posix()}:{number}"
        else:
            source = _safe_source(root, node.split("::", 1)[0])
            candidates = [f"{p.relative_to(root).as_posix()}:{n}" for p, n in locations if p == source]
            label = ", ".join(candidates) or "file:line unavailable in bounded output"
        summaries.append(f"- {kind} {_display(node, 700)} -> {_display(label, 700)}")
        if len(summaries) >= MAX_FAILURE_LOCATIONS:
            break
    return "\n".join(summaries) or "(no individual pytest failure summary available)"


def _excerpts(root: Path, locations: list[tuple[Path, int]], secrets: tuple[str, ...]) -> tuple[str, list[str], int, bool]:
    chunks: list[str] = []
    source_files: list[str] = []
    used = 0
    truncated = False
    grouped: dict[Path, list[int]] = {}
    for path, line in locations:
        grouped.setdefault(path, []).append(line)
    for path, numbers in grouped.items():
        if len(source_files) >= MAX_SOURCE_FILES or used >= MAX_SOURCE_BYTES:
            truncated = True
            break
        # Revalidate immediately before opening; no path extracted from output
        # can select an outside file, excluded name, or symlinked directory.
        safe = _safe_source(root, str(path))
        if safe is None:
            continue
        try:
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
            with os.fdopen(os.open(safe, flags), "rb") as stream:
                size = os.fstat(stream.fileno()).st_size
                data = stream.read(MAX_SOURCE_READ_BYTES)
        except OSError:
            continue
        if b"\x00" in data:
            continue
        # Redact whole source before clipping lines so multi-line keys cannot leak.
        lines = _redact(data.decode("utf-8", errors="replace"), secrets).splitlines()
        indices: set[int] = set()
        for number in numbers:
            indices.update(range(max(1, number - 2), min(len(lines), number + 2) + 1))
        truncated |= size > len(data) or any(number > len(lines) for number in numbers)
        name = path.relative_to(root).as_posix()
        excerpt = f"--- {_display(name)} (requested lines: {', '.join(map(str, numbers))}) ---\n"
        if not indices:
            excerpt += "[requested line outside bounded source prefix; omitted]\n"
        previous = 0
        for index in sorted(indices):
            if previous and index != previous + 1:
                excerpt += "...\n"
            line = lines[index - 1]
            truncated |= len(line) > 240
            excerpt += f"{index:>5}: {line[:240]}{' ...' if len(line) > 240 else ''}\n"
            previous = index
        if chunks:
            excerpt = "\n" + excerpt
        encoded = excerpt.encode("utf-8")
        remaining = MAX_SOURCE_BYTES - used
        if len(encoded) > remaining:
            excerpt = encoded[:remaining].decode("utf-8", errors="ignore")
            truncated = True
        used += len(excerpt.encode("utf-8"))
        chunks.append(excerpt)
        source_files.append(name)
    return "".join(chunks), source_files, used, truncated


def _read_output(stream) -> tuple[str, int, bool]:
    size = os.fstat(stream.fileno()).st_size
    stream.seek(0)
    if size <= MAX_OUTPUT_BYTES:
        data = stream.read(MAX_OUTPUT_BYTES)
        return data.decode("utf-8", errors="replace"), size, False
    head = stream.read(MAX_OUTPUT_BYTES // 2)
    stream.seek(max(0, size - MAX_OUTPUT_BYTES // 2))
    tail = stream.read(MAX_OUTPUT_BYTES // 2)
    text = head.decode("utf-8", errors="replace") + "\n[OUTPUT MIDDLE OMITTED]\n" + tail.decode("utf-8", errors="replace")
    return text, size, True


def _create_windows_job(process):
    """Use a kill-on-close Job Object where Windows permits it; else fallback."""
    if not _WINDOWS:
        return None
    import ctypes
    from ctypes import wintypes

    class BasicLimits(ctypes.Structure):
        _fields_ = [("per_process", ctypes.c_int64), ("per_job", ctypes.c_int64),
                    ("flags", wintypes.DWORD), ("min_working_set", ctypes.c_size_t),
                    ("max_working_set", ctypes.c_size_t), ("active_processes", wintypes.DWORD),
                    ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
                    ("scheduling", wintypes.DWORD)]

    class IOCounts(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in
                    ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("basic", BasicLimits), ("io", IOCounts),
                    ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                    ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t)]

    try:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
        kernel.SetInformationJobObject.restype = wintypes.BOOL
        kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
        kernel.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel.CloseHandle.restype = wintypes.BOOL
        kernel.TerminateJobObject.argtypes = (wintypes.HANDLE, wintypes.UINT)
        kernel.TerminateJobObject.restype = wintypes.BOOL
        handle = kernel.CreateJobObjectW(None, None)
        if not handle:
            return None
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if (kernel.SetInformationJobObject(handle, 9, ctypes.byref(limits), ctypes.sizeof(limits))
                and kernel.AssignProcessToJobObject(handle, wintypes.HANDLE(int(process._handle)))):
            return kernel, handle
        kernel.CloseHandle(handle)
    except (AttributeError, OSError, TypeError, ValueError):
        pass
    return None


def _stop_process_tree(process, job=None) -> None:
    if _WINDOWS:
        if job is not None:
            job[0].TerminateJobObject(job[1], 1)
        else:
            try:
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=2, check=False, shell=False,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            except (OSError, subprocess.TimeoutExpired):
                pass
    else:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except (OSError, ProcessLookupError):
            pass
        try:
            process.wait(timeout=0.25)
        except subprocess.TimeoutExpired:
            pass
        # Kill remaining descendants even if their parent already exited.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (OSError, ProcessLookupError):
            pass
    if process.poll() is None:
        try:
            process.kill()
        except OSError:
            pass
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass


def _report(root: Path, argv: tuple[str, ...], status: str, returncode: int | None,
            raw: str, captured: int, output_truncated: bool, secrets: tuple[str, ...]) -> TestReport:
    output = _redact(raw, secrets)
    locations = _locations(root, output) if status not in {"passed", "no_tests", "missing_pytest"} else []
    excerpt, files, source_bytes, source_truncated = _excerpts(root, locations, secrets)
    failure_locations = [f"{path.relative_to(root).as_posix()}:{line}" for path, line in locations]
    summaries = {
        "passed": "Tests passed.", "failed": "Tests failed (or pytest collection/usage failed).",
        "no_tests": "No tests were collected (pytest exit code 5); this is not a passing test run.",
        "missing_pytest": "pytest is not installed in the selected project interpreter; nothing was installed automatically.",
        "cancelled": "Test run cancelled; the process tree was stopped.",
        "timed_out": "Test run timed out; the process tree was stopped.",
        "output_limit": "Test output limit reached; the process tree was stopped.",
        "error": "Unable to start or complete the test run.",
    }
    text = (
        f"{summaries[status]}\nProject: {_display(str(root), 900)}\n"
        f"Command argv (no shell): {list(argv)!r}\nExit code: {returncode}\n"
        f"Individual pytest failures (limit {MAX_FAILURE_LOCATIONS}):\n"
        + _failure_summary(root, output, locations)
        + "\nFailure locations (validated project files only):\n"
        + ("\n".join("- " + _display(location) for location in failure_locations)
           if failure_locations else "(none available in bounded output)")
        + f"\n\nPytest output (captured {captured} bytes; read limit {MAX_OUTPUT_BYTES} bytes; "
          f"truncated: {'yes' if output_truncated else 'no'}):\n{output.strip() or '(no output)'}\n"
        + f"\nSource excerpts: {len(files)} files; {source_bytes}/{MAX_SOURCE_BYTES} UTF-8 bytes; "
          f"truncated: {'yes' if source_truncated else 'no'}.\n"
          f"Source limits: {MAX_SOURCE_FILES} files, first {MAX_SOURCE_READ_BYTES} bytes/file, "
          "2 context lines each side, 240 characters/line.\n"
        + (excerpt or "(no source excerpts)")
        + "\nSensitive filenames, outside-root files and symlinks are excluded from source excerpts. "
          "Obvious secret assignments and matching secret environment values are redacted. "
          "Review before sharing: arbitrary test output may still contain sensitive data. No files uploaded."
    )
    return TestReport(status == "passed", text, returncode, failure_locations, status,
                      output_truncated, source_bytes, files, source_truncated, argv)


def run_project_tests(path: str | Path, cancel: threading.Event | None = None,
                      timeout: int = 120) -> TestReport:
    """Run [project Python, -m, pytest, -q, --tb=short] without a shell.

    The caller supplies approval. Existing pytest configuration, environment and
    plugin autoload are preserved; nothing is installed. Output is captured to
    a temporary file (not PIPE), polled for cancellation/time/size limits, and
    only a bounded head/tail is read back. Invalid paths/timeouts raise ValueError;
    execution failures instead produce a non-ok TestReport.
    """
    root = resolve_project(path)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        raise ValueError("timeout must be a positive integer number of seconds.")
    argv = (_project_python(root), "-m", "pytest", "-q", "--tb=short")
    env = os.environ.copy()
    secrets = tuple(sorted({value for key, value in env.items()
                            if re.search(r"KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL", key, re.I)
                            and len(value) >= 4}, key=len, reverse=True))
    env.update(PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8", PY_COLORS="0")
    if cancel is not None and cancel.is_set():
        return _report(root, argv, "cancelled", None, "Cancelled before starting pytest.", 0, False, secrets)
    status = ""
    process = job = None
    try:
        with tempfile.TemporaryFile(mode="w+b") as output:
            options = {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                       | getattr(subprocess, "CREATE_NO_WINDOW", 0)} if _WINDOWS else {"start_new_session": True}
            process = subprocess.Popen(list(argv), cwd=root, stdin=subprocess.DEVNULL,
                                       stdout=output, stderr=subprocess.STDOUT, shell=False,
                                       env=env, **options)
            job = _create_windows_job(process)
            deadline = time.monotonic() + timeout
            try:
                while process.poll() is None:
                    if cancel is not None and cancel.is_set():
                        status = "cancelled"
                    elif time.monotonic() >= deadline:
                        status = "timed_out"
                    elif os.fstat(output.fileno()).st_size > MAX_CAPTURE_BYTES:
                        status = "output_limit"
                    if status:
                        break
                    time.sleep(POLL_INTERVAL)
            finally:
                # Also clean up leaked descendants after a normally exited test run.
                _stop_process_tree(process, job)
                if job is not None:
                    job[0].CloseHandle(job[1])
                    job = None
            raw, captured, truncated = _read_output(output)
            code = process.returncode
            if not status:
                if code != 0 and re.search(r"No module named [\"']?pytest(?:[\"']?\b|[\"']?\s|$)", raw):
                    status = "missing_pytest"
                elif code == 5:
                    status = "no_tests"
                else:
                    status = "passed" if code == 0 else "failed"
            return _report(root, argv, status, code, raw, captured, truncated, secrets)
    except (OSError, subprocess.SubprocessError) as exc:
        if process is not None:
            _stop_process_tree(process, job)
        if job is not None:
            job[0].CloseHandle(job[1])
        return _report(root, argv, "error", getattr(process, "returncode", None),
                       f"{type(exc).__name__}: {str(exc)[:2000]}", 0, False, secrets)
