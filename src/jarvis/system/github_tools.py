"""Safe GitHub CLI integration using existing user authentication only.

This module never accepts or stores tokens and never runs ``gh auth login``.
When the Manus connector entry point exists it is preferred; otherwise the
user's existing ``gh`` installation/configuration is used.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any


class GitHubError(RuntimeError):
    """A user-safe GitHub CLI failure."""


_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_TOKEN_RE = re.compile(r"(?:ghp_|github_pat_|gho_|ghu_|ghs_|ghr_|sk-)[A-Za-z0-9_\-]{8,}")
_MAX_OUTPUT = 2 * 1024 * 1024


def _connector_path() -> Path | None:
    config_home = os.environ.get("MANUS_CONFIG_HOME", "").strip()
    if not config_home:
        return None
    candidate = Path(config_home).expanduser() / "connectors" / "github" / ("gh.cmd" if os.name == "nt" else "gh")
    return candidate if candidate.is_file() else None


def _gh_argv(*args: str) -> list[str]:
    executable = str(_connector_path() or shutil.which("gh") or "gh")
    return [executable, *args]


def _safe_text(value: str, limit: int = 4000) -> str:
    text = _TOKEN_RE.sub("[redacted]", value or "")
    return text[:limit]


def _validate_repo(repo: str) -> str:
    value = repo.strip()
    if not _REPO_RE.fullmatch(value):
        raise GitHubError("Repository must use the OWNER/REPOSITORY form.")
    return value


def _validate_workspace(path: str | os.PathLike[str]) -> Path:
    if not isinstance(path, (str, os.PathLike)):
        raise GitHubError("GitHub workspace must be a directory path.")
    value = Path(path).expanduser()
    if not value.is_absolute():
        raise GitHubError("GitHub workspace must be an absolute directory path.")
    try:
        value = value.resolve(strict=False)
    except OSError as exc:
        raise GitHubError("GitHub workspace path is invalid.") from exc
    if value.exists() and not value.is_dir():
        raise GitHubError("GitHub workspace must be a directory.")
    return value


def _run(args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run a fixed gh argv without shell expansion or token-bearing arguments."""
    try:
        return subprocess.run(
            args, cwd=str(cwd) if cwd else None, check=False, shell=False,
            capture_output=True, text=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitHubError(f"GitHub CLI could not be started: {_safe_text(str(exc))}") from exc


def _require_success(result: subprocess.CompletedProcess[str], operation: str) -> str:
    if result.returncode:
        detail = _safe_text((result.stderr or result.stdout).strip())
        raise GitHubError(f"GitHub {operation} failed{': ' + detail if detail else '.'}")
    return _safe_text(result.stdout.strip(), _MAX_OUTPUT)


def status() -> dict[str, Any]:
    """Return existing gh authentication status; never starts an auth flow."""
    result = _run(_gh_argv("auth", "status", "--hostname", "github.com"))
    text = _safe_text((result.stdout or result.stderr).strip())
    return {"authenticated": result.returncode == 0, "message": text or ("Authenticated." if result.returncode == 0 else "Not authenticated.")}


def list_repositories(limit: int = 30) -> list[dict[str, Any]]:
    """List repositories visible to the existing gh login, bounded to 1..100."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise GitHubError("Repository limit must be an integer from 1 to 100.")
    result = _run(_gh_argv("repo", "list", "--limit", str(limit), "--json", "nameWithOwner,description,isPrivate,url"))
    output = _require_success(result, "repository listing")
    try:
        data = json.loads(output or "[]")
    except json.JSONDecodeError as exc:
        raise GitHubError("GitHub returned an invalid repository list.") from exc
    if not isinstance(data, list):
        raise GitHubError("GitHub returned an invalid repository list.")
    return [item for item in data if isinstance(item, dict)]


def clone_repository(repo: str, destination: str | os.PathLike[str] | None = None) -> str:
    """Clone one OWNER/REPOSITORY into an optional existing workspace.

    The destination is passed as one argv item. The parent must already exist;
    this avoids silently creating or selecting an unexpected location.
    """
    repository = _validate_repo(repo)
    cwd = None
    args = _gh_argv("repo", "clone", repository)
    if destination is not None:
        cwd = _validate_workspace(destination)
        if not cwd.exists():
            raise GitHubError("Clone destination must be an existing directory.")
        args.append(str(cwd))
    result = _run(args, cwd=cwd)
    _require_success(result, "clone")
    return f"Cloned {repository}" + (f" into {cwd}" if cwd else ".")


def create_private_repository(name: str, destination: str | os.PathLike[str] | None = None) -> str:
    """Create a private repository using existing gh auth (not registered as an action)."""
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", name.strip()):
        raise GitHubError("Repository name may contain only letters, numbers, dots, dashes and underscores.")
    args = _gh_argv("repo", "create", name.strip(), "--private")
    cwd = _validate_workspace(destination) if destination is not None else None
    if cwd is not None:
        if not cwd.exists():
            raise GitHubError("Repository destination must be an existing directory.")
        args.extend(["--source", str(cwd)])
    result = _run(args, cwd=cwd)
    return _require_success(result, "creation") or f"Created private repository {name.strip()}."
