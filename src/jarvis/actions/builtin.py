"""Registered fixed actions, with any terminal command requiring its own exact approval."""
from __future__ import annotations

import os
import re
import time
import subprocess
import urllib.parse
from difflib import SequenceMatcher
from pathlib import Path

from .apps import find_app
from .registry import Action, ActionError, Context, Registry, Result

KNOWN_SITES = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "github": "https://github.com",
    "reddit": "https://www.reddit.com",
    "twitter": "https://x.com",
    "x": "https://x.com",
    "wikipedia": "https://www.wikipedia.org",
    "netflix": "https://www.netflix.com",
    "twitch": "https://www.twitch.tv",
    "outlook": "https://outlook.live.com/mail",
    "steam": "https://store.steampowered.com",
    "maps": "https://maps.google.com",
}
DOMAIN_RE = re.compile(r"^(?:https?://)?([a-z0-9-]+(?:\.[a-z0-9-]+)+)(?:[/?#].*)?$", re.I)


def resolve_site(target: str) -> str:
    t = (target or "").strip().lower()
    if not t or len(t) > 200:
        raise ActionError("Tell me which website to open.")
    if t in KNOWN_SITES:
        return KNOWN_SITES[t]
    m = DOMAIN_RE.match(t)
    if m:
        url = t if t.startswith(("http://", "https://")) else "https://" + t
        if urllib.parse.urlparse(url).scheme in ("http", "https"):
            return url
    raise ActionError(f"I don't recognise '{target}' as a website. Give me a site name like YouTube or a domain.")


def _need(args: dict, key: str, label: str) -> str:
    v = args.get(key)
    if not isinstance(v, str) or not v.strip():
        raise ActionError(f"Missing {label}.")
    return v.strip()[:200]


def _open_website(args, ctx: Context) -> Result:
    url = resolve_site(_need(args, "site", "website"))
    if not ctx.open_url(url):
        raise ActionError("The browser could not be launched.")
    requested = _need(args, "site", "website")
    label = {"youtube": "YouTube", "gmail": "Gmail", "github": "GitHub"}.get(requested.casefold(), requested.title())
    return Result(True, f"Opened {label}.")


def _open_email(args, ctx: Context) -> Result:
    url = KNOWN_SITES["gmail"]
    if not ctx.open_url(url):
        raise ActionError("The browser could not be launched.")
    return Result(True, "Opened Gmail in your default browser (assumed your email service).")


def _open_whatsapp(args, ctx: Context) -> Result:
    """Launch WhatsApp Desktop even when the Microsoft Store app has no .lnk shortcut."""
    candidates = (
        "whatsapp:",
        r"shell:AppsFolder\5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App",
    )
    for target in candidates:
        try:
            ctx.start_file(target)
            return Result(True, "Opened WhatsApp Desktop.")
        except OSError:
            continue
    found = find_app("whatsapp", ctx.list_apps())
    if found:
        label, path = found
        try:
            ctx.start_file(str(path))
            return Result(True, f"Opened {label}.")
        except OSError:
            pass
    raise ActionError("WhatsApp Desktop was not found. Install it from Microsoft Store or create its Start Menu shortcut.")


def _google_search(args, ctx: Context) -> Result:
    q = _need(args, "query", "search query")
    if ctx.web_answer:
        try:
            answer = (ctx.web_answer(q) or "").strip()
        except Exception:
            answer = ""
        if answer:
            return Result(True, answer)
    url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(q)
    if not ctx.open_url(url):
        raise ActionError("The browser could not be launched.")
    return Result(True, f"Opened Google search results for '{q}'.")


def _youtube(args, ctx: Context) -> Result:
    from .web import first_youtube_video, youtube_results_url

    q = _need(args, "query", "video name")
    video = first_youtube_video(q, ctx.http_get_text)
    if video:
        if not ctx.open_url(video):
            raise ActionError("The browser could not be launched.")
        return Result(True, f"Opened the first YouTube result for '{q}'.")
    if not ctx.open_url(youtube_results_url(q)):
        raise ActionError("The browser could not be launched.")
    return Result(True, f"Couldn't pick a video automatically, so I opened YouTube results for '{q}'.")


def _open_app(args, ctx: Context) -> Result:
    from .apps import find_app

    name = _need(args, "name", "application name")
    found = find_app(name, ctx.list_apps())
    if not found:
        raise ActionError(f"I couldn't find an installed app matching '{name}'.")
    label, path = found
    try:
        ctx.start_file(str(path))
    except OSError:
        raise ActionError(f"Windows could not launch '{label}'.")
    return Result(True, f"Asked Windows to launch '{label}'.")


FOLDERS = {"downloads": "Downloads", "documents": "Documents", "desktop": "Desktop",
           "pictures": "Pictures", "music": "Music", "videos": "Videos"}


def _open_folder(args, ctx: Context) -> Result:
    name = _need(args, "folder", "folder name").lower().replace("my ", "").strip()
    sub = FOLDERS.get(name)
    if not sub:
        raise ActionError("I can only open Downloads, Documents, Desktop, Pictures, Music or Videos.")
    path = Path.home() / sub
    if not path.is_dir():
        raise ActionError(f"The {sub} folder was not found.")
    try:
        ctx.start_file(str(path))
    except OSError:
        raise ActionError("Windows could not open that folder.")
    return Result(True, f"Asked Windows to open your {sub} folder.")


def _system_stats(args, ctx: Context) -> Result:
    return Result(True, ctx.snapshot_text())


def _camera_answer(args, ctx: Context) -> Result:
    if not ctx.camera_answer:
        raise ActionError("Camera analysis is unavailable. Start the camera preview first.")
    question = args.get("question") if isinstance(args.get("question"), str) else "What is in front of me?"
    answer = ctx.camera_answer(question.strip()[:500])
    if not answer:
        raise ActionError("I could not analyze the camera frame.")
    return Result(True, answer)


def _live_screen(args, ctx: Context) -> Result:
    if not ctx.live_screen_preview:
        raise ActionError("Live screen preview is unavailable.")
    message = ctx.live_screen_preview()
    if not isinstance(message, str) or not message.strip():
        raise ActionError("Live screen preview is unavailable.")
    return Result(True, message)


# --- Steam -----------------------------------------------------------------
def _appid(value) -> int:
    if type(value) is int:
        appid = value
    elif isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}", value):
        appid = int(value)
    else:
        raise ActionError("Steam appid must be numeric, not a URI or command.")
    if not 1 <= appid <= 4294967295:
        raise ActionError("Invalid Steam appid.")
    return appid


def steam_roots() -> list[Path]:
    """Detect Steam through Windows registry and conventional installation locations."""
    candidates = []
    try:
        import winreg
        for hive, key, value in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Valve\Steam", "InstallPath"),
        ):
            try:
                with winreg.OpenKey(hive, key) as handle:
                    path, _ = winreg.QueryValueEx(handle, value)
                    if isinstance(path, str):
                        candidates.append(Path(path))
            except OSError:
                continue
    except ImportError:
        pass
    for name in ("ProgramFiles(x86)", "ProgramFiles", "PROGRAMW6432"):
        if os.environ.get(name):
            candidates.append(Path(os.environ[name]) / "Steam")
    roots = []
    for path in candidates:
        try:
            if (path / "steamapps").is_dir() and path.resolve() not in roots:
                roots.append(path.resolve())
        except OSError:
            continue
    return roots[:10]


def _bounded_text(path: Path, limit: int) -> str:
    with path.open("rb") as handle:
        data = handle.read(limit + 1)
    if len(data) > limit:
        raise ValueError("File too large")
    return data.decode("utf-8-sig", errors="replace")


def steam_libraries() -> list[Path]:
    libraries = []
    for root in steam_roots():
        if root not in libraries:
            libraries.append(root)
        try:
            text = _bounded_text(root / "steamapps" / "libraryfolders.vdf", 262144)
            # Modern path fields and the older numeric-key format. No eval/VDF code execution.
            values = re.findall(r'"(?:path|[0-9]+)"\s*"([^"\r\n]+)"', text, re.I)
            for value in values[:30]:
                path = Path(value.replace("\\\\", "\\"))
                if path.is_absolute() and (path / "steamapps").is_dir() and path.resolve() not in libraries:
                    libraries.append(path.resolve())
                    if len(libraries) >= 20:
                        return libraries
        except (OSError, ValueError):
            continue
    return libraries


def installed_steam_games() -> list[dict]:
    """Local manifests are evidence of registration, not proof all game files exist."""
    games = {}
    for root in steam_libraries():
        try:
            for count, manifest in enumerate((root / "steamapps").glob("appmanifest_*.acf")):
                if count >= 1000:
                    break
                try:
                    if manifest.is_symlink():
                        continue
                    match = re.fullmatch(r"appmanifest_([0-9]{1,10})\.acf", manifest.name)
                    if not match:
                        continue
                    appid = _appid(match.group(1))
                    text = _bounded_text(manifest, 65536)
                    fields = dict(re.findall(r'"(appid|name|installdir)"\s*"([^"\r\n]*)"', text, re.I))
                    fields = {k.lower(): v for k, v in fields.items()}
                    if _appid(fields.get("appid", "")) != appid:
                        continue
                    name = re.sub(r"[\x00-\x1f\x7f]", " ", fields.get("name", f"Steam app {appid}"))[:200]
                    games[appid] = {"appid": appid, "name": name, "manifest": str(manifest)}
                    if len(games) >= 250:
                        return sorted(games.values(), key=lambda g: g["name"].lower())
                except (OSError, ValueError, ActionError):
                    continue
        except OSError:
            continue
    return sorted(games.values(), key=lambda g: g["name"].lower())


def _steam_list(args: dict, ctx: Context) -> Result:
    games = installed_steam_games()
    if not games:
        return Result(True, "No local Steam game manifests found. Check that Steam is installed and its libraries are available.")
    return Result(True, "Local Steam manifests (up to 250; file presence not verified):\n" +
                  "\n".join(f"{g['name']} — appid {g['appid']}" for g in games))


def _steam_prepare(args: dict, ctx: Context):
    if "appid" in args:
        appid = _appid(args["appid"])
        return {"appid": appid, "name": f"Steam app {appid}"}, (
            f"Open Steam's install dialog for app {appid}? This may download game files and use disk space. "
            "Availability/ownership are checked by Steam. No purchase is made by JARVIS.")
    game = _need(args, "game", "game name")
    if re.fullmatch(r"[0-9]{1,10}", game):
        return _steam_prepare({"appid": game}, ctx)
    url = "https://store.steampowered.com/api/storesearch/?term=" + urllib.parse.quote_plus(game) + "&l=english&cc=US"
    try:
        data = ctx.http_get_json(url)
        items = data.get("items") or []
    except Exception:
        raise ActionError("Could not search the Steam store (network problem).")
    if not items:
        raise ActionError(f"No Steam game found for '{game}'.")
    top = items[0]
    if not isinstance(top, dict):
        raise ActionError("Steam returned an invalid search result.")
    appid = _appid(top.get("id"))
    price = (top.get("price") or {}).get("final")
    cost = f"store price ${price / 100:.2f} USD" if type(price) is int and price >= 0 else "price/ownership unverified"
    name = re.sub(r"[\x00-\x1f\x7f]", " ", str(top.get("name", game)))[:200]
    return {"appid": appid, "name": name}, (
        f"Open Steam's install dialog for '{name}' (Steam app {appid}, {cost})? "
        "This may download files and use disk space. Steam handles availability/ownership; purchases are never made by JARVIS."
    )


def _steam_install(args: dict, ctx: Context) -> Result:
    appid = _appid(args.get("appid"))
    try:
        ctx.start_file(f"steam://install/{appid}")
    except OSError:
        raise ActionError("Could not reach the Steam client. Is Steam installed?")
    return Result(True, f"Asked Steam to open the install dialog for '{args.get('name')}'. Finish there; I can't confirm the download.")


def _steam_uninstall_prepare(args: dict, ctx: Context):
    games = installed_steam_games()
    requested_name = str(args.get("game", ""))
    if "appid" in args:
        appid = _appid(args["appid"])
        matches = [g for g in games if g["appid"] == appid]
    else:
        name = _need(args, "game", "installed game name")
        matches = [g for g in games if g["name"].casefold() == name.casefold()]
        if not matches and re.fullmatch(r"[0-9]{1,10}", name):
            matches = [g for g in games if g["appid"] == _appid(name)]
        if not matches:
            # Manifest names often contain edition/platform suffixes while the
            # user says the store's shorter display name. Resolve only a single
            # strong candidate; never silently choose between similar games.
            query = re.sub(r"[^a-z0-9]+", " ", name.casefold()).strip()
            q_words = set(query.split())
            if len(q_words) == 1:
                token_matches = [g for g in games if query in set(re.sub(r"[^a-z0-9]+", " ", g["name"].casefold()).split())]
                if len(token_matches) > 1:
                    choices = ", ".join(f"{g['name']} ({g['appid']})" for g in token_matches[:5])
                    raise ActionError(f"Several installed Steam games resemble '{name}': {choices}. Specify the exact name or appid.")
                # A lone partial word is not enough to select an uninstall
                # target; require the exact manifest name or a multi-word query.
                raise ActionError("No installed Steam game matched that name. Say 'list installed Steam games' to see exact names/appids.")
            ranked = []
            for game in games:
                title = re.sub(r"[^a-z0-9]+", " ", game["name"].casefold()).strip()
                words = set(title.split())
                overlap = len(q_words & words) / max(1, len(q_words | words))
                score = max(SequenceMatcher(None, query, title).ratio(), overlap)
                # A one-word request such as "Fortress" is too ambiguous for
                # automatic matching; multi-word store/manifest variants such
                # as "Meltdown Core Demo" remain eligible.
                if len(q_words) >= 2 and (query in title or title in query):
                    score = max(score, 0.84)
                if score >= 0.62:
                    ranked.append((score, game))
            ranked.sort(key=lambda item: item[0], reverse=True)
            if ranked and (len(ranked) == 1 or ranked[0][0] >= ranked[1][0] + 0.12):
                matches = [ranked[0][1]]
            elif ranked:
                choices = ", ".join(f"{g['name']} ({g['appid']})" for _, g in ranked[:5])
                raise ActionError(f"Several installed Steam games resemble '{name}': {choices}. Specify the exact name or appid.")
    if not matches:
        raise ActionError("No installed Steam game matched that name. Say 'list installed Steam games' to see exact names/appids.")
    if len(matches) != 1:
        raise ActionError("More than one installed game has that name. Specify its numeric appid.")
    game = matches[0]
    matched_note = " The name was matched to this installed manifest; verify it before approving." if requested_name and requested_name.casefold() != game["name"].casefold() else ""
    return dict(game), (f"Open Steam's uninstall dialog for '{game['name']}' (appid {game['appid']})?{matched_note} "
                        f"Local manifest: {game['manifest']}. Steam may remove local game files; "
                        "saved games/mods may be affected. Finish or cancel in Steam; JARVIS cannot verify removal.")


def _steam_uninstall(args: dict, ctx: Context) -> Result:
    appid = _appid(args.get("appid"))
    if not any(g["appid"] == appid and g["manifest"] == args.get("manifest") for g in installed_steam_games()):
        raise ActionError("That Steam manifest changed or disappeared; request uninstall again.")
    try:
        ctx.start_file(f"steam://uninstall/{appid}")
    except OSError:
        raise ActionError("Could not reach the Steam client. Is Steam installed?")
    return Result(True, f"Asked Steam to open the uninstall dialog for '{args.get('name')}'. Finish there; removal has not been verified.")


# --- Installed Windows applications ----------------------------------------
def installed_windows_apps() -> list[dict]:
    """Read registered Windows uninstall entries; never executes registry data while scanning."""
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []
    locations = (
        (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    )
    found = {}
    for hive, path in locations:
        try:
            with winreg.OpenKey(hive, path) as root:
                for index in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        subkey = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, subkey) as entry:
                            def value(name, default=""):
                                try:
                                    return winreg.QueryValueEx(entry, name)[0]
                                except OSError:
                                    return default
                            display = value("DisplayName")
                            uninstall = value("QuietUninstallString") or value("UninstallString")
                            if not isinstance(display, str) or not display.strip() or not isinstance(uninstall, str) or not uninstall.strip():
                                continue
                            if value("SystemComponent", 0) == 1 or value("NoRemove", 0) == 1:
                                continue
                            item = {"name": re.sub(r"[\x00-\x1f\x7f]", " ", display).strip()[:200],
                                    "publisher": str(value("Publisher", ""))[:120],
                                    "version": str(value("DisplayVersion", ""))[:80],
                                    "uninstall": uninstall.strip()[:2000], "key": subkey}
                            found[(item["name"].casefold(), item["uninstall"])] = item
                    except OSError:
                        continue
        except OSError:
            continue
    return sorted(found.values(), key=lambda item: item["name"].casefold())[:1000]


def _windows_app_list(args: dict, ctx: Context) -> Result:
    apps = installed_windows_apps()
    if not apps:
        return Result(True, "No registered Windows applications with an uninstall entry were found. This action is available on Windows only.")
    preview = ", ".join(a["name"] for a in apps[:8])
    extra = f" ועוד {len(apps) - 8}" if len(apps) > 8 else ""
    return Result(True, f"מצאתי {len(apps)} תוכנות מותקנות. למשל: {preview}{extra}. אמור 'uninstall <name>' להסרה.")


def _windows_app_check(args: dict, ctx: Context) -> Result:
    requested = _need(args, "name", "application name")
    apps = installed_windows_apps()
    exact = next((a for a in apps if a["name"].casefold() == requested.casefold()), None)
    if exact:
        return Result(True, f"'{exact['name']}' עדיין מותקנת.")
    return Result(True, f"לא מצאתי רשומת התקנה עבור '{requested}'. ייתכן שהיא הוסרה, או שאין לה רשומת uninstall.")


def _windows_app_prepare(args: dict, ctx: Context):
    requested = _need(args, "name", "application name")
    if len(requested) > 120 or any(ord(c) < 32 for c in requested):
        raise ActionError("Invalid application name.")
    # winget performs the installed-package lookup itself, including Store apps
    # that do not expose a conventional uninstall registry entry.
    return {"name": requested}, (f"Use winget to uninstall '{requested}' from this computer?")


def _windows_app_uninstall(args: dict, ctx: Context) -> Result:
    name = _need(args, "name", "application name")
    if not ctx.command_exec:
        raise ActionError("winget uninstall is unavailable in this build.")
    package = name.replace("'", "''")
    command = ("winget uninstall --exact --name '" + package + "' "
               "--accept-source-agreements --disable-interactivity")
    try:
        output = ctx.command_exec(command, "")
    except Exception as exc:
        raise ActionError(f"winget could not uninstall '{name}': {exc}")
    return Result(True, f"winget uninstalled '{name}'.\n{str(output)[-1200:]}")


# --- Downloads -------------------------------------------------------------
def _download(args: dict, ctx: Context) -> Result:
    what = _need(args, "name", "software name")
    if len(what) > 120 or any(ord(c) < 32 for c in what):
        raise ActionError("Invalid software name.")
    if not ctx.command_exec:
        raise ActionError("winget installation is unavailable in this build.")
    # The value is passed as a quoted PowerShell literal, never concatenated as
    # an executable command. winget resolves the package through its configured
    # sources and handles the download/install itself.
    package = what.replace("'", "''")
    command = ("winget install --name '" + package + "' "
               "--accept-source-agreements --accept-package-agreements")
    try:
        output = ctx.command_exec(command, "")
    except Exception as exc:
        raise ActionError(f"winget could not install '{what}': {exc}")
    return Result(True, f"winget installed or updated '{what}'.\n{str(output)[-1200:]}")


# --- Safe optimisation -----------------------------------------------------
def temp_dir() -> Path:
    return Path(os.environ.get("TEMP") or "/tmp")


def _temp_scan(args: dict, ctx: Context):
    root = temp_dir()
    cutoff = time.time() - 24 * 3600
    files, total = [], 0
    try:
        for p in root.iterdir():
            try:
                if p.is_file() and p.stat().st_mtime < cutoff:
                    files.append(p)
                    total += p.stat().st_size
            except OSError:
                continue
    except OSError:
        raise ActionError("Could not read your temp folder.")
    if not files:
        raise ActionError("No old temporary files to clean (nothing older than 24 hours).")
    return {"files": [str(f) for f in files]}, (
        f"Delete {len(files)} temporary files older than 24 hours from your temp folder "
        f"({total / 1048576:.1f} MB)? Files in use are skipped."
    )


def _temp_clean(args: dict, ctx: Context) -> Result:
    root = temp_dir().resolve()
    removed = skipped = 0
    for f in args.get("files", []):
        p = Path(f)
        try:
            if p.resolve().parent != root:  # only direct children of the temp folder
                skipped += 1
                continue
            p.unlink()
            removed += 1
        except OSError:
            skipped += 1
    return Result(True, f"Deleted {removed} files; skipped {skipped} (in use or protected).")


# --- GitHub (existing gh/connector authentication only) --------------------
def _github_list(args: dict, ctx: Context) -> Result:
    if not ctx.github_list_repos:
        raise ActionError("GitHub integration is unavailable.")
    repos = ctx.github_list_repos(30)
    if not repos:
        return Result(True, "No GitHub repositories were returned.")
    lines = []
    for repo in repos[:30]:
        if isinstance(repo, dict):
            name = str(repo.get("nameWithOwner", "unknown"))
            visibility = "private" if repo.get("isPrivate") else "public"
            lines.append(f"{name} ({visibility})")
    return Result(True, "GitHub repositories:\n" + "\n".join(lines))


def _github_clone(args: dict, ctx: Context) -> Result:
    if not ctx.github_clone_repo:
        raise ActionError("GitHub integration is unavailable.")
    repo = _need(args, "repo", "repository (OWNER/REPOSITORY)")
    destination = args.get("destination")
    if destination is not None and not isinstance(destination, str):
        raise ActionError("Clone destination must be a directory path.")
    return Result(True, ctx.github_clone_repo(repo, destination))


def _github_clone_prepare(args: dict, ctx: Context):
    repo = _need(args, "repo", "repository (OWNER/REPOSITORY)")
    destination = args.get("destination")
    if destination is not None and not isinstance(destination, str):
        raise ActionError("Clone destination must be a directory path.")
    label = f" into '{destination}'" if destination else " into the configured GitHub workspace"
    resolved = {"repo": repo}
    if destination:
        resolved["destination"] = destination
    return resolved, f"Clone GitHub repository '{repo}'{label}? This downloads repository files to this computer."


def build_registry() -> Registry:
    r = Registry()
    r.register(Action("camera_answer", "Analyze one latest local camera-preview frame; never continuous and never saved.",
                      {"question": "what to identify or describe"}, _camera_answer,
                      tags=["vision", "camera", "one-shot", "no-pc-control"]))
    r.register(Action("live_screen_preview", "Start a local live screen preview. Frames stay on this computer and are not uploaded or analyzed automatically.",
                      {}, _live_screen, needs_pc=True, tags=["local", "screen", "preview"]))
    r.register(Action("open_website", "Open a website in the default browser.", {"site": "site name (e.g. YouTube) or domain"}, _open_website))
    r.register(Action("open_email", "Open the user's email in the browser.", {}, _open_email))
    r.register(Action("open_whatsapp", "Launch WhatsApp Desktop, including the Microsoft Store app.", {}, _open_whatsapp,
                      needs_pc=True, tags=["whatsapp", "desktop", "pc-control"]))
    r.register(Action("google_search", "Search the web and answer with current information (falls back to opening Google). Use for facts, prices, sports, anything recent.", {"query": "search text"}, _google_search))
    r.register(Action("youtube_search", "Search YouTube and open the first video result.", {"query": "video name"}, _youtube))
    r.register(Action("open_app", "Launch an installed desktop application by name.", {"name": "app name"}, _open_app,
                      needs_pc=True, argument_types={"name": str}))
    r.register(Action("open_folder", "Open a standard user folder in File Explorer (Downloads, Documents, Desktop, Pictures, Music, Videos).",
                      {"folder": "folder name"}, _open_folder, needs_pc=True))
    r.register(Action("system_stats", "Show current CPU, RAM, GPU, disk and network statistics.", {}, _system_stats))
    r.register(Action("steam_install", "Find a game or use its numeric appid; ask before opening Steam's install dialog.",
                      {"game": "game name (omit when appid supplied)", "appid": "optional numeric Steam appid"},
                      _steam_install, sensitive=True, needs_pc=True, prepare=_steam_prepare,
                      argument_types={"game": str, "appid": (int, str)}))
    r.register(Action("steam_uninstall", "Uninstall one exactly matched locally installed Steam game; Steam displays its own dialog.",
                      {"game": "exact installed game name", "appid": "optional numeric Steam appid instead of game"},
                      _steam_uninstall, sensitive=True, needs_pc=True, prepare=_steam_uninstall_prepare,
                      argument_types={"game": str, "appid": (int, str)}))
    r.register(Action("steam_list_games", "List up to 250 installed game names and appids from local Steam library manifests.",
                      {}, _steam_list, needs_pc=True))
    r.register(Action("list_installed_apps", "List registered Windows applications that have an uninstall entry; read-only.",
                      {}, _windows_app_list, needs_pc=True))
    r.register(Action("check_installed_app", "Check whether one registered Windows application is still installed; read-only.",
                      {"name": "application name"}, _windows_app_check, needs_pc=True,
                      argument_types={"name": str}))
    r.register(Action("uninstall_app", "Uninstall one exactly matched registered Windows application after confirmation.",
                      {"name": "installed application name"}, _windows_app_uninstall, sensitive=True, needs_pc=True,
                      prepare=_windows_app_prepare, argument_types={"name": str}))
    r.register(Action("download_software", "Install software through the Windows Package Manager (winget).",
                      {"name": "software name"}, _download, sensitive=True, needs_pc=True,
                      confirm_text=lambda a: f"Use winget to download and install '{a.get('name', '')}' on this computer?"))
    r.register(Action("optimize_performance", "Safe optimisation: delete old temp files (asks first).", {},
                      _temp_clean, sensitive=True, needs_pc=True, prepare=_temp_scan))
    r.register(Action("list_github_repos", "List repositories visible to the existing GitHub CLI login (read-only).",
                      {}, _github_list, needs_pc=True))
    r.register(Action("clone_github_repo", "Clone one GitHub repository after confirmation using existing gh authentication.",
                      {"repo": "OWNER/REPOSITORY", "destination": "optional existing absolute directory"},
                      _github_clone, sensitive=True, needs_pc=True, prepare=_github_clone_prepare,
                      argument_types={"repo": str, "destination": str}))
    from . import desktop, mail
    desktop.register(r)
    mail.register(r)
    from . import personal
    personal.register(r)
    return r
