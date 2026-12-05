"""Action registry: add a capability by registering one Action. The model can only pick registered names."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


class ActionError(Exception):
    """User-safe failure message."""


@dataclass
class Result:
    ok: bool
    message: str


@dataclass
class Context:
    """Injectable side-effect hooks (replaced in tests)."""
    open_url: Callable[[str], bool]
    start_file: Callable[[str], None]
    snapshot_text: Callable[[], str]
    http_get_json: Callable[[str], Any]
    list_apps: Callable[[], dict]
    # PC-control hooks (injected by the controller; safe defaults keep them disabled in tests)
    pc_control: Callable[[], bool] = lambda: False
    screen_answer: Callable[[str], str] = lambda q: ""
    # Volume/media keys only (no general keyboard or mouse control).
    keys: Callable[[str], None] = lambda k: None
    system_cmd: Callable[[str], None] = lambda n: None
    # Parent supplies a read-only IMAP/keyring callback; never take credentials from a plan.
    mail_read: Callable[[int], str] | None = None
    # Fixed PowerShell argv, no elevation, timeout/output bounds are the controller's responsibility.
    command_exec: Callable[[str, str], str] | None = None
    memory_command: Callable[[str, dict], str] | None = None
    project_check: Callable[[], str] | None = None
    daily_briefing: Callable[[], str] | None = None
    set_sleep_timer: Callable[[int], None] | None = None
    github_status: Callable[[], dict] | None = None
    github_list_repos: Callable[[int], list] | None = None
    github_clone_repo: Callable[[str, str | None], str] | None = None
    # Requests a local camera preview on the UI thread; never open a camera here.
    camera_preview: Callable[[], str] | None = None
    # Requests one-shot analysis of the latest local camera frame through the UI.
    camera_answer: Callable[[str], str] | None = None
    # Requests the local live screen preview; no frame is uploaded or analyzed automatically.
    live_screen_preview: Callable[[], str] | None = None
    # Fetch a public web page as text (used to resolve the first YouTube result).
    http_get_text: Callable[[str], str] | None = None
    # Answer a question from live web search (grounded model); None/"" means "not available".
    web_answer: Callable[[str], str] | None = None


@dataclass
class Action:
    name: str
    description: str
    params: dict[str, str]
    handler: Callable[[dict, Context], Result]
    sensitive: bool = False
    needs_pc: bool = False  # requires the 'Allow PC control' switch in Settings
    # Optional: resolve details before confirmation. Returns (resolved_args, confirmation_text|None).
    prepare: Callable[[dict, Context], tuple[dict, str | None]] | None = None
    confirm_text: Callable[[dict], str] | None = None
    tags: list[str] = field(default_factory=list)
    argument_types: dict[str, type | tuple[type, ...]] = field(default_factory=dict)

    def validate_args(self, args: dict) -> None:
        """Strict types for opted-in tools, before any preparation or side effects."""
        if not self.argument_types:
            return
        for key, value in args.items():
            expected = self.argument_types.get(key)
            if expected is None:
                raise ActionError(f"Unknown parameter '{key}' for {self.name}.")
            types = expected if isinstance(expected, tuple) else (expected,)
            if type(value) not in types:  # bool must not masquerade as an integer
                raise ActionError(f"Invalid type for '{key}' in {self.name}.")


class Registry:
    def __init__(self):
        self._actions: dict[str, Action] = {}

    def register(self, action: Action) -> Action:
        self._actions[action.name] = action
        return action

    def get(self, name: str) -> Action | None:
        return self._actions.get(name)

    def names(self) -> list[str]:
        return sorted(self._actions)

    def catalogue(self) -> str:
        lines = []
        for a in self._actions.values():
            params = ", ".join(f"{k}: {v}" for k, v in a.params.items()) or "no params"
            lines.append(f'- "{a.name}" ({params}): {a.description}')
        return "\n".join(lines)
