"""Find installed apps via Start Menu shortcuts. No model-generated commands are ever executed."""
from __future__ import annotations

import difflib
import os
import re
from pathlib import Path


def _roots() -> list[Path]:
    roots = []
    for var, sub in (("ProgramData", "Microsoft/Windows/Start Menu/Programs"),
                     ("APPDATA", "Microsoft/Windows/Start Menu/Programs")):
        base = os.environ.get(var)
        if base:
            roots.append(Path(base) / sub)
    return [r for r in roots if r.exists()]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", s.lower()).strip()


def list_apps(roots: list[Path] | None = None) -> dict[str, Path]:
    apps: dict[str, Path] = {}
    for root in roots if roots is not None else _roots():
        for p in root.rglob("*.lnk"):
            apps.setdefault(_norm(p.stem), p)
    return apps


def find_app(query: str, apps: dict[str, Path] | None = None) -> tuple[str, Path] | None:
    """Return (display_name, shortcut) for a confident match, else None."""
    apps = apps if apps is not None else list_apps()
    q = _norm(query)
    if not q or not apps:
        return None
    if q in apps:
        return q, apps[q]
    contains = [k for k in apps if q in k]
    if contains:
        k = min(contains, key=len)
        return k, apps[k]
    close = difflib.get_close_matches(q, list(apps), n=1, cutoff=0.8)
    return (close[0], apps[close[0]]) if close else None
