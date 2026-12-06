"""Update check and download from the project's GitHub Releases.

* check() asks GitHub for the latest published release (one anonymous request,
  no user data) and returns it when it is newer than this build.
* download() fetches the installer only from this repository's release assets,
  with a size limit, and verifies its SHA-256 before it can run.
* run_installer() starts the installer silently; it closes JARVIS, keeps settings,
  memory and keys, and opens the new version when it is done.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import httpx

from ..version import GITHUB_REPO, __version__

API = "https://api.github.com/repos/{repo}/releases/latest"
ASSET_NAME = "JARVIS-Desk-Setup.exe"
MAX_BYTES = 1_000_000_000
HEADERS = {"Accept": "application/vnd.github+json", "User-Agent": "JARVIS-Desk-updater",
           "X-GitHub-Api-Version": "2022-11-28"}
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class UpdateError(Exception):
    pass


@dataclass
class UpdateInfo:
    version: str
    notes: str
    page_url: str
    download_url: str
    size: int
    sha256: str          # "" when the release publishes no checksum (then only the page is offered)


def parse_version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", (text or "").lstrip("vV").split("-")[0])
    return tuple(int(n) for n in nums) or (0,)


def is_newer(remote: str, current: str = __version__) -> bool:
    a, b = parse_version(remote), parse_version(current)
    width = max(len(a), len(b))
    return a + (0,) * (width - len(a)) > b + (0,) * (width - len(b))


def _allowed_download(url: str, repo: str) -> bool:
    p = urlparse(url)
    return (p.scheme == "https" and p.hostname == "github.com"
            and p.path.startswith(f"/{repo}/releases/download/"))


def check(repo: str = GITHUB_REPO, current: str = __version__, *,
          client: httpx.Client | None = None) -> UpdateInfo | None:
    """The newer release, or None (no repo set, up to date, or nothing to install)."""
    if not repo or not REPO_RE.match(repo):
        return None
    own = client is None
    client = client or httpx.Client(timeout=10, follow_redirects=True)
    try:
        resp = client.get(API.format(repo=repo), headers=HEADERS)
        if resp.status_code == 404:          # no releases yet
            return None
        resp.raise_for_status()
        data = resp.json()
        tag = str(data.get("tag_name") or "")
        if data.get("draft") or data.get("prerelease") or not is_newer(tag, current):
            return None
        assets = {a.get("name"): a for a in data.get("assets") or [] if isinstance(a, dict)}
        exe = assets.get(ASSET_NAME)
        if not exe or not _allowed_download(str(exe.get("browser_download_url") or ""), repo):
            return None
        sha = ""
        digest = str(exe.get("digest") or "")
        if digest.lower().startswith("sha256:"):
            sha = digest.split(":", 1)[1]
        elif ASSET_NAME + ".sha256" in assets:
            url = str(assets[ASSET_NAME + ".sha256"].get("browser_download_url") or "")
            if _allowed_download(url, repo):
                text = client.get(url, headers={"User-Agent": HEADERS["User-Agent"]}).text
                sha = (re.findall(r"\b[0-9a-fA-F]{64}\b", text) or [""])[0]
        return UpdateInfo(version=tag.lstrip("vV"), notes=str(data.get("body") or "").strip()[:4000],
                          page_url=str(data.get("html_url") or f"https://github.com/{repo}/releases/latest"),
                          download_url=exe["browser_download_url"], size=int(exe.get("size") or 0),
                          sha256=sha.lower())
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    finally:
        if own:
            client.close()


def download(info: UpdateInfo, *, repo: str = GITHUB_REPO, progress: Callable[[int, int], None] | None = None,
             cancel: threading.Event | None = None, client: httpx.Client | None = None,
             dest_dir: Path | None = None) -> Path:
    """Download and verify the installer; returns its path."""
    if not info.sha256:
        raise UpdateError("This release has no checksum, so it cannot be installed automatically.")
    if not _allowed_download(info.download_url, repo):
        raise UpdateError("The update does not come from this app's GitHub releases.")
    if info.size > MAX_BYTES:
        raise UpdateError("The update is unexpectedly large.")
    folder = dest_dir or Path(tempfile.gettempdir()) / "JARVIS-update"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ASSET_NAME
    partial = target.with_suffix(".part")
    digest = hashlib.sha256()
    own = client is None
    client = client or httpx.Client(timeout=60, follow_redirects=True)
    try:
        with client.stream("GET", info.download_url, headers={"User-Agent": HEADERS["User-Agent"]}) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length") or info.size or 0)
            done = 0
            with partial.open("wb") as f:
                for chunk in resp.iter_bytes(1 << 16):
                    if cancel and cancel.is_set():
                        raise UpdateError("Update cancelled.")
                    done += len(chunk)
                    if done > MAX_BYTES:
                        raise UpdateError("The update is unexpectedly large.")
                    digest.update(chunk)
                    f.write(chunk)
                    if progress:
                        progress(done, total)
        if digest.hexdigest() != info.sha256:
            raise UpdateError("The downloaded update failed its integrity check, so it was deleted.")
        partial.replace(target)
        return target
    except httpx.HTTPError as exc:
        raise UpdateError(f"The update could not be downloaded ({type(exc).__name__}).") from None
    finally:
        if own:
            client.close()
        if partial.exists():
            partial.unlink(missing_ok=True)


def run_installer(path: Path) -> None:
    """Start the silent update. The installer closes JARVIS and opens the new version."""
    subprocess.Popen([str(path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/UPDATE=1"],
                     close_fds=True)
