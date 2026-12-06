"""Start local Ollama and warm the configured model when JARVIS launches."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

OLLAMA_BASE_URL = "http://127.0.0.1:11434"
STARTUP_MODEL = "gemma4:12b"
KEEP_ALIVE = "30m"


def _request_json(path: str, payload: dict[str, Any] | None = None, timeout: float = 8.0) -> dict[str, Any]:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_BASE_URL + path,
        data=data,
        headers={"Content-Type": "application/json"} if data is not None else {},
        method="POST" if data is not None else "GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not isinstance(result, dict):
        raise RuntimeError("Ollama returned an unexpected response")
    return result


def _find_ollama() -> str | None:
    found = shutil.which("ollama")
    if found:
        return found
    if os.name == "nt":
        candidates = []
        local_app_data = os.environ.get("LOCALAPPDATA")
        program_files = os.environ.get("ProgramFiles")
        if local_app_data:
            candidates.append(Path(local_app_data) / "Programs" / "Ollama" / "ollama.exe")
        if program_files:
            candidates.append(Path(program_files) / "Ollama" / "ollama.exe")
        for path in candidates:
            if path.is_file():
                return str(path)
    return None


def _start_server(executable: str) -> None:
    kwargs: dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
        "env": {**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"},
    }
    if os.name == "nt":
        # CREATE_NO_WINDOW (not DETACHED_PROCESS) gives ollama a hidden console that its runner
        # child processes inherit; a detached server makes each runner pop up its own console window.
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200) | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen([executable, "serve"], **kwargs)


def _wait_for_server(timeout: float = 45.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            _request_json("/api/tags", timeout=2.0)
            return True
        except (OSError, urllib.error.URLError, TimeoutError, ValueError, RuntimeError):
            time.sleep(0.5)
    return False


def _model_names(response: dict[str, Any]) -> set[str]:
    models = response.get("models", [])
    if not isinstance(models, list):
        return set()
    names = set()
    for item in models:
        if isinstance(item, dict):
            name = item.get("model") or item.get("name")
            if isinstance(name, str):
                names.add(name)
    return names


def _pull_model(model: str) -> None:
    request = urllib.request.Request(
        OLLAMA_BASE_URL + "/api/pull",
        data=json.dumps({"name": model, "stream": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    print(f"[Ollama] Downloading missing model {model}; this may take a while and use several GB of disk/network.", flush=True)
    with urllib.request.urlopen(request, timeout=120.0) as response:
        for line in response:
            if not line.strip():
                continue
            status = json.loads(line.decode("utf-8"))
            if not isinstance(status, dict):
                continue
            if status.get("error"):
                raise RuntimeError(str(status["error"]))
            if status.get("status") == "success":
                return
    # Some compatible Ollama versions may close the stream without a final status.
    if model not in _model_names(_request_json("/api/tags")):
        raise RuntimeError(f"Ollama did not confirm that {model} was downloaded")


def ensure_ollama_model(model: str = STARTUP_MODEL) -> None:
    """Ensure Ollama is running and the model is loaded; safe to call in a daemon thread."""
    try:
        try:
            tags = _request_json("/api/tags")
        except (OSError, urllib.error.URLError, TimeoutError, ValueError, RuntimeError):
            executable = _find_ollama()
            if not executable:
                raise RuntimeError("Ollama was not found. Install Ollama and make sure its CLI is available, then restart JARVIS.")
            print("[Ollama] Starting the local Ollama server…", flush=True)
            _start_server(executable)
            if not _wait_for_server():
                raise RuntimeError("Ollama did not start at http://127.0.0.1:11434")
            tags = _request_json("/api/tags")

        if model not in _model_names(tags):
            _pull_model(model)

        try:
            running = _model_names(_request_json("/api/ps"))
        except (OSError, urllib.error.URLError, TimeoutError, ValueError, RuntimeError):
            running = set()
        if model not in running:
            print(f"[Ollama] Loading {model} for JARVIS…", flush=True)
            _request_json(
                "/api/generate",
                {"model": model, "prompt": " ", "stream": False, "keep_alive": KEEP_ALIVE,
                 # Same context size as chat requests, so the first question doesn't reload the model.
                 "options": {"num_predict": 1, "num_ctx": 8192}},
                timeout=1800.0,
            )
        print(f"[Ollama] {model} is ready. It will remain loaded for {KEEP_ALIVE} after the last request.", flush=True)
    except Exception as exc:
        # Ollama is optional for the rest of JARVIS; don't prevent the desktop app from opening.
        print(f"[Ollama] Startup skipped: {exc}", file=sys.stderr, flush=True)
