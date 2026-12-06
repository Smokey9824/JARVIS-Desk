"""User-approved terminal execution. Never call this without showing the exact command for approval."""
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import threading
import time


def run(command: str, cwd: str = "", cancel: threading.Event | None = None) -> str:
    if os.name != "nt":
        raise RuntimeError("Terminal control is currently supported on Windows only.")
    if not isinstance(command, str) or not command.strip() or len(command) > 4000:
        raise RuntimeError("A readable command of at most 4000 characters is required.")
    work = Path(cwd).expanduser().resolve() if cwd else Path.home()
    if not work.is_dir():
        raise RuntimeError("The selected working directory does not exist.")
    prefix = "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; $OutputEncoding = [Console]::OutputEncoding; "
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", prefix + command],
            cwd=work, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        deadline = time.monotonic() + 60
        stopped = ""
        while process.poll() is None:
            if (cancel and cancel.is_set()) or time.monotonic() >= deadline or output.tell() > 2_000_000:
                stopped = "Cancelled by you" if cancel and cancel.is_set() else "Time/output limit reached"
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True, timeout=10, check=False,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                break
            time.sleep(0.1)
        output.seek(0)
        text = output.read(16000).decode("utf-8", errors="replace").strip()
        status = f"{stopped or 'Command finished'}; exit code {process.returncode}."
        result = status + ("\n" + text if text else "\nNo output.")
        if stopped or process.returncode != 0:
            raise RuntimeError(result)
        return result
