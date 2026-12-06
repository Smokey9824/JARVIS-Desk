"""Install Ollama and download a model for the first-run setup wizard.

Only runs when the user clicks Install in the wizard. Ollama is installed per
user with winget; if winget is missing, the official installer is downloaded
from ollama.com, its Authenticode signature is checked, and it runs silently.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Callable

from . import ollama_startup as ol

Progress = Callable[[str, int], None]          # (message, percent 0-100 or -1 for busy)
INSTALLER_URL = "https://ollama.com/download/OllamaSetup.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
LOCAL_MODELS = {
    "gemma4:12b": "Gemma 4 12B: best answers, about 8 GB, needs 16 GB RAM",
    "qwen3:4b": "Qwen 3 4B: faster, about 2.5 GB, for 8 GB RAM",
    "llama3.2:3b": "Llama 3.2 3B: smallest, about 2 GB",
}


def ollama_installed() -> bool:
    return ol._find_ollama() is not None


def server_running() -> bool:
    try:
        ol._request_json("/api/tags", timeout=2.0)
        return True
    except Exception:
        return False


def installed_models() -> set[str]:
    try:
        return ol._model_names(ol._request_json("/api/tags", timeout=3.0))
    except Exception:
        return set()


def _run(cmd: list[str], timeout: float) -> int:
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=timeout, creationflags=NO_WINDOW if os.name == "nt" else 0).returncode


def _signed_by_ollama(path: Path) -> bool:
    script = ("$s = Get-AuthenticodeSignature -LiteralPath $env:JARVIS_CHECK; "
              "if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'Ollama') { exit 0 } else { exit 1 }")
    try:
        return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                              env={**os.environ, "JARVIS_CHECK": str(path)}, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
                              creationflags=NO_WINDOW).returncode == 0
    except Exception:
        return False


def _download_installer(progress: Progress, dest: Path) -> None:
    with urllib.request.urlopen(INSTALLER_URL, timeout=60) as resp:
        total = int(resp.headers.get("Content-Length") or 0)
        done = 0
        with dest.open("wb") as f:
            while chunk := resp.read(1 << 16):
                f.write(chunk)
                done += len(chunk)
                if done > 2_000_000_000:
                    raise RuntimeError("The Ollama download is larger than expected.")
                progress("Downloading Ollama...", int(done * 100 / total) if total else -1)


def install_ollama(progress: Progress) -> None:
    """Install Ollama for the current user. Raises RuntimeError with a user-safe message."""
    if ollama_installed():
        progress("Ollama is already installed.", 100)
        return
    if os.name != "nt":
        raise RuntimeError("Automatic install is only available on Windows. Install Ollama from ollama.com.")
    winget = shutil.which("winget")
    if winget:
        progress("Installing Ollama with winget (a few minutes)...", -1)
        try:
            _run([winget, "install", "--id", "Ollama.Ollama", "--exact", "--silent", "--scope", "user",
                  "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"], 1800)
        except subprocess.TimeoutExpired:
            pass
        if ollama_installed():
            progress("Ollama installed.", 100)
            return
    with tempfile.TemporaryDirectory() as tmp:
        setup = Path(tmp) / "OllamaSetup.exe"
        _download_installer(progress, setup)
        progress("Checking the installer signature...", -1)
        if not _signed_by_ollama(setup):
            raise RuntimeError("The downloaded installer is not signed by Ollama, so it was not run.")
        progress("Installing Ollama (a few minutes)...", -1)
        _run([str(setup), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], 1800)
    if not ollama_installed():
        raise RuntimeError("Ollama could not be installed. Install it from ollama.com, then click Check again.")
    progress("Ollama installed.", 100)


def start_server(progress: Progress) -> None:
    if server_running():
        return
    exe = ol._find_ollama()
    if not exe:
        raise RuntimeError("Ollama is not installed yet.")
    progress("Starting Ollama...", -1)
    ol._start_server(exe)
    if not ol._wait_for_server(60):
        raise RuntimeError("Ollama did not start. Open Ollama once from the Start menu, then try again.")


def pull_model(model: str, progress: Progress) -> None:
    """Download a model with a progress percentage."""
    model = model.strip()
    if not model:
        raise RuntimeError("Choose a model first.")
    if model in installed_models():
        progress(f"{model} is already downloaded.", 100)
        return
    req = urllib.request.Request(ol.OLLAMA_BASE_URL + "/api/pull",
                                 data=json.dumps({"name": model, "stream": True}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=300) as resp:
        for line in resp:
            if not line.strip():
                continue
            status = json.loads(line.decode("utf-8"))
            if not isinstance(status, dict):
                continue
            if status.get("error"):
                raise RuntimeError(f"Ollama could not download {model}: {status['error']}")
            total, done = status.get("total") or 0, status.get("completed") or 0
            pct = int(done * 100 / total) if total else -1
            progress(f"Downloading {model}: {status.get('status', '')}", pct)
            if status.get("status") == "success":
                break
    if model not in installed_models():
        raise RuntimeError(f"Ollama did not confirm that {model} was downloaded.")
    progress(f"{model} is ready.", 100)


def setup_local(model: str, progress: Progress) -> None:
    install_ollama(progress)
    start_server(progress)
    pull_model(model, progress)
