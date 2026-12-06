"""Instant, offline command parsing for the common requests. Falls back to Gemini (returns None) otherwise."""
from __future__ import annotations

import re

from . import apps as apps_mod
from .builtin import FOLDERS, KNOWN_SITES, DOMAIN_RE
from .planner import MAX_STEPS, Plan, Step
from .registry import Context, Registry

FILLER = re.compile(r"^(?:(?:hey|hi|hello|ok|okay|היי|הי|אוקיי)\s+)?(?:(?:jarvis|ג['׳’]?א?ר(?:ו?ו)?(?:ב|וי|י|בי)ס)[,]?\s+)?"
                    r"(?:please\s+|can you\s+|could you\s+|would you\s+|בבקשה\s+|אפשר\s+|תוכל\s+)*", re.I)
SPLIT = re.compile(r"\s*(?:,\s*(?:and\s+)?(?:then\s+)?|\band then\b|\bthen\b|\band\b)\s+", re.I)


def _clean(t: str) -> str:
    t = t.strip().strip(".!?").strip()
    t = FILLER.sub("", t)
    t = re.sub(r"\s+(?:please|for me)$", "", t, flags=re.I)
    return t.strip()


def _open_target(target: str, ctx: Context) -> Step | None:
    t = target.lower().removeprefix("the ").removeprefix("my ").strip()
    if t in ("email", "mail", "e-mail", "inbox"):
        return Step("open_email", {})
    if t in FOLDERS:
        return Step("open_folder", {"folder": t})
    if t in KNOWN_SITES or DOMAIN_RE.match(t):
        return Step("open_website", {"site": t})
    if apps_mod.find_app(target, ctx.list_apps()):
        return Step("open_app", {"name": target})
    return None


# ---------------------------------------------------------------- YouTube / video requests
# A video request is ONE job: search YouTube and play the first video. It is matched on the
# whole sentence before splitting, so "open YouTube and search SpongeBob" never becomes
# "open YouTube" + "Google SpongeBob".
_YT = r"(?:youtube|you tube|יוטיוב|יו טיוב|יוטוב)"
_HE_VERB = r"(?:תפתח|פתח|תפתחי|פתחי|תנגן|נגן|תנגני|תפעיל|הפעל|תפעילי|תראה|הראה|תראי|תשים|שים|תחפש|חפש|תחפשי|חפשי|תמצא|מצא)"
_EN_VERB = r"(?:open|play|watch|show|put on|find|search(?: for)?|look up|pull up|bring up)"
# The second verb in "open YouTube and <verb> X" must be a search/play verb, so that
# "open YouTube and then open Discord" stays two separate commands.
_HE_SEARCH = r"(?:תחפש|חפש|תחפשי|חפשי|תנגן|נגן|תנגני|תפעיל|הפעל|תפעילי|תראה|הראה|תראי|תשים|שים|תמצא|מצא)"
_VIDEO_NOISE = re.compile(
    r"^(?:(?:me|me a|a|an|the|some|לי|את|לי את)\s+)*"
    r"(?:(?:youtube\s+)?(?:video|videos|clip|clips|episode|episodes|song|music video)\s+(?:of|about|for|from|with)?\s*"
    r"|(?:סרטון|סרטונים|קליפ|פרק|פרקים|שיר|וידאו)(?:\s+(?:של|על|עם|מ|מה|ל))?\s*)?"
    r"(?:(?:of|about|the|של|על|את)\s+)?", re.I)


def _video_query(q: str) -> str:
    q = q.strip().strip(".!?,\"'").strip()
    q = _VIDEO_NOISE.sub("", q, count=1).strip()
    q = re.sub(rf"\s+(?:on|in|from)\s+{_YT}$|\s+(?:ב|ב-|מ)\s*{_YT}$", "", q, flags=re.I).strip()
    return q.strip(".!?,\"' ")


def youtube_intent(raw: str) -> Step | None:
    """Return one youtube_search step for any 'play/open/search ... video / on YouTube' request."""
    t = _clean(raw)
    patterns = [
        # open youtube and search/play X  |  go to youtube and look up X
        rf"(?:{_EN_VERB}|go to|take me to)\s+(?:the\s+)?{_YT}(?:\s+app)?\s*(?:,\s*)?(?:and\s+)?(?:then\s+)?"
        rf"(?:search(?: for)?|play|find|look up|show(?: me)?|put on|watch)\s+(.+)$",
        # תפתח יוטיוב ותחפש X  |  פתח את יוטיוב ותנגן X
        rf"{_HE_VERB}\s+(?:לי\s+)?(?:את\s+)?{_YT}\s*,?\s*(?:ואז\s+)?ו?{_HE_SEARCH}\s+(?:לי\s+)?(?:את\s+)?(.+)$",
        rf"{_HE_VERB}\s+(?:לי\s+)?(?:את\s+)?{_YT}\s*,?\s*ו(?:ת)?(?:חפש|נגן|פעיל|ראה|שים|מצא)\s+(?:לי\s+)?(?:את\s+)?(.+)$",
        # play X on youtube  |  search youtube for X  |  youtube X
        rf"{_EN_VERB}\s+(.+?)\s+(?:on|in|from)\s+{_YT}$",
        rf"(?:search\s+)?{_YT}\s+(?:for\s+)?(.+)$",
        # תחפש ביוטיוב X  |  תפתח X ביוטיוב
        rf"{_HE_VERB}\s+(?:לי\s+)?(?:ב|ב-)\s*{_YT}\s+(?:את\s+)?(.+)$",
        rf"{_HE_VERB}\s+(?:לי\s+)?(.+?)\s+(?:ב|ב-|מ)\s*{_YT}$",
        # open a video of X  |  play the SpongeBob episode  |  תפתח סרטון של בובספוג
        rf"(?:{_EN_VERB}\s+)?(?:me\s+)?(?:a|an|the|some)?\s*(?:{_YT}\s+)?(?:video|videos|clip|episode|music video)s?\s+(?:of|about|for|from|with)\s+(.+)$",
        rf"{_EN_VERB}\s+(?:me\s+)?(?:a|an|the|some)?\s*(.+?)\s+(?:{_YT}\s+)?(?:video|videos|clip|episode|music video)s?$",
        rf"(?:{_HE_VERB}\s+)?(?:לי\s+)?(?:את\s+)?(?:סרטון|סרטונים|קליפ|פרק|פרקים|וידאו)\s+(?:של|על|עם|מ)?\s*(.+)$",
    ]
    for pat in patterns:
        if m := re.match(pat, t, re.I):
            q = _video_query(m.group(1))
            if q and not re.fullmatch(_YT, q, re.I):
                return Step("youtube_search", {"query": q})
    return None


def _one(raw: str, ctx: Context) -> Step | None:
    t = _clean(raw)
    low = t.lower()
    if yt := youtube_intent(t):
        return yt
    if re.fullmatch(r"(?:daily briefing|(?:show |give me |my )?(?:daily |morning |evening )briefing|סיכום יומי|תן לי סיכום יומי|סיכום בוקר|סיכום ערב)", low):
        return Step("daily_briefing", {})
    if re.fullmatch(r"(?:list|show)(?: my| the)? github repositor(?:y|ies)|(?:list|show)(?: my| the)? github repositories|github repos", low):
        return Step("list_github_repos", {})
    if m := re.fullmatch(r"(?:clone|download) github (?:repo|repository) ([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", low):
        return Step("clone_github_repo", {"repo": m.group(1)})
    if re.fullmatch(r"(?:test my project|check my project|run pytest|run (?:project )?tests|scan (?:my |the )?project|בדוק את הפרויקט|בדוק פרויקט|הרץ בדיקות|תריץ בדיקות)", low):
        return Step("project_check", {})
    if re.fullmatch(r"(?:list memories|show memories|what do you remember|הצג זיכרונות|מה אתה זוכר)", low):
        return Step("list_memories", {})
    if re.fullmatch(r"(?:what do you see|what is this|what's this|analyze camera|analyze the camera|analyze what is in front of me|מה אתה רואה|מה אתה רואה עכשיו|מה זה|מה זה הדבר הזה|נתח את המצלמה|נתח מה יש מולי|מה יש מולי)", low):
        return Step("camera_answer", {"question": t})
    if re.fullmatch(r"(?:start|open|activate|show)(?: the)? (?:live )?(?:screen|screen preview|live screen preview)|(?:show|view) my screen live|(?:הפעל|פתח|הצג) (?:את )?(?:המסך החי|תצוגת מסך חיה|מסך חי)", low):
        return Step("live_screen_preview", {})
    if re.fullmatch(r"(?:clear (?:all )?memories|forget everything|מחק את כל הזיכרונות|מחק זיכרונות)", low):
        return Step("clear_memories", {})
    if m := re.fullmatch(r"(?:forget (?:memory )?|delete memory |מחק זיכרון |שכח זיכרון )(\d+)", low):
        return Step("forget_memory", {"id": int(m.group(1))})
    if m := re.fullmatch(r"(?:complete task |finish task |סיים משימה |השלם משימה )(\d+)", low):
        return Step("complete_task", {"id": int(m.group(1))})
    if m := re.match(r"(?:remember preference[ :]+|זכור העדפה[ :]+)(.+)$", t, re.I):
        return Step("remember", {"text": m.group(1), "category": "preference"})
    if m := re.match(r"(?:remember idea[ :]+|זכור רעיון[ :]+)(.+)$", t, re.I):
        return Step("remember", {"text": m.group(1), "category": "idea"})
    if m := re.match(r"(?:remember (?:that )?|תזכור ש|זכור ש|תזכור: ?)(.+)$", t, re.I):
        return Step("remember", {"text": m.group(1), "category": "fact"})
    if m := re.match(r"(?:add task[ :]+|הוסף משימה[ :]+)(.+)$", t, re.I):
        return Step("remember", {"text": m.group(1), "category": "task"})
    if m := re.match(r"(?:uninstall|remove)\s+(.+?)\s+(?:from|in|on)\s+steam$", low):
        return Step("steam_uninstall", {"game": m.group(1)})
    if m := re.match(r"(?:uninstall|remove)\s+(.+)$", low):
        return Step("uninstall_app", {"name": m.group(1).strip()})
    if m := re.match(r"(?:is|check if|check whether)\s+(.+?)\s+(?:still\s+)?(?:installed|removed|uninstalled)$", low):
        return Step("check_installed_app", {"name": m.group(1).strip()})
    if m := re.match(r"(?:did|has)\s+(.+?)\s+(?:get\s+)?(?:removed|uninstalled)$", low):
        return Step("check_installed_app", {"name": m.group(1).strip()})
    if re.search(r"\b(check|review|scan|look through)\b.*\b(email|emails|mail|inbox)\b", low):
        return Step("review_inbox", {})
    if re.match(r"(?:list|show)(?: my| the)? (?:installed )?steam games$", low):
        return Step("steam_list_games", {})
    if re.match(r"(?:list|show)(?: my| the)? installed (?:apps|applications|programs)$", low):
        return Step("list_installed_apps", {})
    if re.match(r"(?:list|show|inspect)(?: the)? (?:running )?(?:processes|tasks)$", low):
        return Step("list_processes", {})
    if re.fullmatch(r"(?:open|launch|start|run) (?:the )?(?:whatsapp|whatsapp desktop)(?: app| application)?(?: on (?:my )?computer)?|(?:פתח|הפעל|הרץ) (?:את )?(?:whatsapp|וואטסאפ)(?: desktop)?", low):
        return Step("open_whatsapp", {})
    if m := re.match(r'list files(?: in)?\s+(.+)$', t, re.I):
        return Step("list_files", {"path": m.group(1).strip('"')})
    if m := re.match(r'read (?:the )?file\s+(.+)$', t, re.I):
        return Step("read_file", {"path": m.group(1).strip('"')})
    if m := re.match(r'(copy|move) file\s+"([^"]+)"\s+to\s+"([^"]+)"$', t, re.I):
        return Step(m.group(1).lower() + "_file", {"source": m.group(2), "destination": m.group(3)})
    if m := re.match(r"(?:find|search for) (?:the )?file\s+(.+)$", t, re.I):
        return Step("find_files", {"query": m.group(1)})
    if m := (re.match(r"(?:חפש|חפשי|תחפש|נגן|הפעל|תפעיל|פתח|תפתח|תראה לי|הראה לי)\s+(?:לי\s+)?(.+?)\s+(?:ב|ב-)\s*יוטיוב$", t, re.I)
             or re.match(r"(?:חפש|חפשי|תחפש)\s+(?:ב|ב-)\s*יוטיוב\s+(?:את\s+)?(.+)$", t, re.I)):
        return Step("youtube_search", {"query": m.group(1).strip()})
    if m := (re.match(r"(?:חפש|חפשי|תחפש)\s+(?:ב|ב-)\s*גוגל\s+(?:את\s+)?(.+)$", t, re.I)
             or re.match(r"(?:חפש|חפשי|תחפש)\s+(?:לי\s+)?(.+?)\s+(?:ב|ב-)\s*גוגל$", t, re.I)):
        return Step("google_search", {"query": m.group(1).strip()})
    if m := re.match(r"(?:play|watch)\s+(.+?)\s+on\s+youtube$", low) or re.match(r"(?:search\s+)?youtube(?:\s+for)?\s+(.+)$", low):
        return Step("youtube_search", {"query": m.group(1)})
    if m := re.match(r"(?:search|find)\s+(?:my\s+)?local\s+(?:music|files?)\s+(?:for\s+)?(.+)$", low):
        return Step("media_search", {"query": m.group(1), "source": "local"})
    if m := re.match(r"(?:set|start)\s+(?:a\s+)?sleep\s+timer\s+(?:for\s+)?(\d+)\s+minutes?$", low) or re.match(r"sleep\s+timer\s+(\d+)\s*(?:minutes?|mins?)?$", low):
        return Step("set_sleep_timer", {"minutes": int(m.group(1))})
    if m := re.match(r"(?:הגדר|שים|קבע)\s+טיימר\s+שינה\s*(?:למשך|ל)?\s*-?\s*(\d+)\s*דקות?", t, re.I):
        return Step("set_sleep_timer", {"minutes": int(m.group(1))})
    if re.fullmatch(r"(?:next|skip)(?: the)?(?: song| track| media)?|(?:הבא|דלג)(?: על השיר)?|(?:העבר|דלג) לשיר הבא", low):
        return Step("media_next", {})
    if re.fullmatch(r"(?:previous|prev|last)(?: the)?(?: song| track| media)?|(?:הקודם|השיר הקודם)|חזור לשיר הקודם", low):
        return Step("media_previous", {})
    if re.fullmatch(r"(?:pause|play|resume|stop)(?: the)?(?: music| song| video| media)?|(?:השהה|עצור|המשך|נגן)(?: את המוזיקה| את השיר| מוזיקה)?", low):
        return Step("media_play_pause", {})
    if m := re.match(r"(?:download|install|get)\s+(.+?)\s+(?:on|from|in|through)\s+steam$", low):
        return Step("steam_install", {"game": m.group(1)})
    if m := re.match(r"(?:search|google|look up)(?:\s+(?:google|the web|online))?(?:\s+for)?\s+(.+)$", low):
        return Step("google_search", {"query": m.group(1)})
    if m := re.match(r"(?:download|get)\s+(.+)$", low):
        return Step("download_software", {"name": m.group(1)})
    if m := re.match(r"(?:open|launch|start|run|go to|take me to|show me)\s+(.+)$", low):
        return _open_target(m.group(1), ctx)
    if re.search(r"\b(check|show|how'?s|what'?s)\b.*\b(pc|computer|system|cpu|ram|gpu)\b.*\b(performance|stats|usage|status)?\b", low) \
            or re.search(r"\b(pc|system) (performance|stats|status)\b", low):
        return Step("system_stats", {})
    if re.search(r"\b(increase|improve|boost|optimi[sz]e|speed up|clean)\b.*\b(performance|pc|computer|temp|system)\b", low):
        return Step("optimize_performance", {})
    if m := re.match(r"(?:turn\s+)?volume\s+(up|down)(?:\s+(\d+))?$", low) or re.match(r"(?:turn it |turn the volume )(up|down)$", low):
        args = {"direction": m.group(1)}
        if m.lastindex and m.lastindex >= 2 and m.group(2):
            args["steps"] = int(m.group(2))
        return Step("volume", args)
    if re.match(r"(?:un)?mute(?: (?:the )?(?:sound|volume|pc|computer))?$", low):
        return Step("volume", {"direction": "mute"})
    if re.match(r"lock (?:my |the )?(?:pc|computer|screen)$", low):
        return Step("lock_screen", {})
    if re.match(r"(?:shut ?down|turn off)(?: my| the)?(?: pc| computer)?$", low):
        return Step("power", {"action": "shutdown"})
    if re.match(r"restart(?: my| the)?(?: pc| computer)?$", low):
        return Step("power", {"action": "restart"})
    if re.match(r"cancel (?:the )?(?:shut ?down|restart)$", low):
        return Step("power", {"action": "cancel_shutdown"})
    if re.search(r"\b(look at|see|check|read|what'?s on|what is on|share)\b.*\b(my )?screen\b", low) or \
            re.match(r"(?:help me with|what'?s wrong with) (?:this|that|my screen)", low):
        return Step("look_at_screen", {"question": t})
    if m := re.match(r"close\s+(.+)$", low):
        return Step("close_app", {"name": m.group(1).removeprefix("the ").removeprefix("my ")})
    return None


def quick_plan(text: str, reg: Registry, ctx: Context) -> Plan | None:
    """Return a Plan if EVERY part of the request is a recognised command, else None (ask Gemini)."""
    whole = _one(text, ctx) if re.search(r"\b(?:screen|camera)\b", text, re.I) or re.fullmatch(r"(?:what is this|what do you see|מה זה|מה אתה רואה)\??", _clean(text), re.I) else None
    if whole and whole.action in {"look_at_screen", "camera_answer"}:
        return Plan(reply="", steps=[whole])
    # A YouTube/video request is one job (search YouTube, play the video): never split it.
    if yt := youtube_intent(text):
        return Plan(reply="", steps=[yt])
    # Do not split quoted file paths or email-review wording such as 'review ...
    # and flag suspicious messages' into fabricated independent commands.
    direct = _one(text, ctx)
    if direct and direct.action in {"review_inbox", "read_file", "list_files", "copy_file", "move_file",
                                   "remember", "list_memories", "forget_memory", "clear_memories", "complete_task",
                                   "project_check", "daily_briefing", "camera_answer"}:
        if direct.action != "review_inbox" or not re.search(r"\b(?:then|and then)\b", text, re.I):
            return Plan(reply="", steps=[direct])
    parts = [p for p in SPLIT.split(_clean(text)) if p]
    if not parts or len(parts) > MAX_STEPS:
        return None
    steps = []
    for p in parts:
        s = _one(p, ctx)
        if s is None or reg.get(s.action) is None:
            return None
        steps.append(s)
    return Plan(reply="", steps=steps)
