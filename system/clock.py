"""Answer "what time is it" / "what's the date" from the PC clock, instantly and offline."""
from __future__ import annotations

import re
from datetime import datetime

# Languages offered in Settings → Response language (the five most widely spoken).
LANGUAGES = {"en": "English", "zh": "中文 (Mandarin Chinese)", "hi": "हिन्दी (Hindi)",
             "es": "Español (Spanish)", "fr": "Français (French)"}
LANGUAGE_NAMES = {"en": "English", "zh": "Simplified Mandarin Chinese", "hi": "Hindi",
                  "es": "Spanish", "fr": "French"}

TIME_RE = re.compile(
    r"\bwhat(?:'s| is)? (?:the )?time\b|\bwhat time is it\b|\btell me the time\b|\b(?:the )?current time\b"
    r"|\btime is it\b|\bdo you know the time\b"
    r"|מה השעה|כמה השעה|מה השעה עכשיו|תגיד לי מה השעה|מה השעה כרגע"
    r"|qu[eé] hora es|quelle heure"
    r"|几点|什么时间|现在时间|几点钟"
    r"|कितने बजे|क्या समय|समय क्या", re.I)
DATE_RE = re.compile(
    r"\bwhat(?:'s| is)? (?:the |today'?s )?date\b|\bwhat day is (?:it|today)\b|\btoday'?s date\b|\bwhat'?s today\b"
    r"|מה התאריך|איזה יום היום|איזה תאריך|מה היום בשבוע|איזה יום זה היום"
    r"|qu[eé] (?:d[ií]a|fecha) es|quelle (?:date|jour)|quel jour"
    r"|几号|星期几|今天是什么日子|日期"
    r"|आज (?:क्या )?(?:तारीख|दिन)|कौन सा दिन", re.I)

_HE_DAYS = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]
_HE_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר"]
_ES_DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
_ES_MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_FR_DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_FR_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
_ZH_DAYS = ["一", "二", "三", "四", "五", "六", "日"]
_HI_DAYS = ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"]
_HI_MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
_EN_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
_EN_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


_FILLER = re.compile(
    r"\b(?:please|now|right now|currently|exactly|jarvis|hey|ok|okay|it|is|today|the|me|tell|do you know|can you|"
    r"por favor|ahora|hoy|est-il|il|maintenant|aujourd'hui)\b"
    r"|עכשיו|כרגע|בבקשה|היום|תגיד לי|תגידי לי|לי|את|现在|今天|请|अभी|आज|बताओ|हैं|है|क्या|[?？!.,،。！¿¡-]", re.I)


def _plain_question(text: str) -> bool:
    """True when nothing but the time/date question is asked (not 'time in Tokyo' or 'time until Friday')."""
    rest = DATE_RE.sub(" ", TIME_RE.sub(" ", text))
    rest = _FILLER.sub(" ", rest)
    return len(rest.split()) == 0


def detect_language(text: str) -> str:
    """Script-based guess used when the setting is Automatic: he, zh, hi, es, fr or en."""
    if re.search(r"[֐-׿]", text):
        return "he"
    if re.search(r"[一-鿿]", text):
        return "zh"
    if re.search(r"[ऀ-ॿ]", text):
        return "hi"
    low = text.casefold()
    if re.search(r"[¿¡ñ]|\bqu[eé] hora\b|\bqu[eé] d[ií]a\b|\bfecha\b", low):
        return "es"
    if re.search(r"\bquelle\b|\bquel jour\b|\bheure\b|[àâçèêëîïôûœ]", low):
        return "fr"
    return "en"


def format_time(now: datetime, lang: str) -> str:
    hm = now.strftime("%H:%M")
    if lang == "he":
        return f"השעה {hm}."
    if lang == "es":
        return f"{'Es la' if now.hour in (1, 13) else 'Son las'} {hm}."
    if lang == "fr":
        return f"Il est {now.hour} h {now.minute:02d}."
    if lang == "zh":
        return f"现在是{now.hour}点{now.minute:02d}分。"
    if lang == "hi":
        return f"अभी {hm} बजे हैं।"
    return f"It's {now.strftime('%I:%M %p').lstrip('0')}."


def format_date(now: datetime, lang: str) -> str:
    d, m, y, wd = now.day, now.month - 1, now.year, now.weekday()
    if lang == "he":
        return f"היום יום {_HE_DAYS[wd]}, {d} ב{_HE_MONTHS[m]} {y}."
    if lang == "es":
        return f"Hoy es {_ES_DAYS[wd]}, {d} de {_ES_MONTHS[m]} de {y}."
    if lang == "fr":
        return f"Nous sommes le {_FR_DAYS[wd]} {d} {_FR_MONTHS[m]} {y}."
    if lang == "zh":
        return f"今天是{y}年{m + 1}月{d}日，星期{_ZH_DAYS[wd]}。"
    if lang == "hi":
        return f"आज {_HI_DAYS[wd]}, {d} {_HI_MONTHS[m]} {y} है।"
    return f"Today is {_EN_DAYS[wd]}, {_EN_MONTHS[m]} {d}, {y}."


def clock_reply(text: str, setting: str = "auto", now: datetime | None = None) -> str | None:
    """The spoken answer for a time/date question, or None if the text isn't one."""
    asks_time, asks_date = bool(TIME_RE.search(text or "")), bool(DATE_RE.search(text or ""))
    if not (asks_time or asks_date) or len(text) > 80 or not _plain_question(text):
        return None
    now = now or datetime.now()
    lang = setting if setting in LANGUAGES else detect_language(text)
    parts = ([format_time(now, lang)] if asks_time else []) + ([format_date(now, lang)] if asks_date else [])
    return " ".join(parts)


def now_for_prompt(now: datetime | None = None) -> str:
    now = now or datetime.now()
    return now.strftime("%A, %B %d, %Y, %H:%M")
