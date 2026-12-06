"""Reject transcripts that are noise hallucinations (one word repeated) or JARVIS hearing its own voice."""
from __future__ import annotations

import re
from collections import Counter


def _tokens(text: str) -> list[str]:
    # Unicode words: Hebrew and other supported STT languages are speech too.
    return re.findall(r"[^\W_]+(?:['’][^\W_]+)*", text.casefold(), flags=re.UNICODE)


def is_garbage(text: str) -> bool:
    t = _tokens(text)
    if len(t) == 0 or len(text.strip()) < 2:
        return True
    if len(t) >= 4:
        top = Counter(t).most_common(1)[0][1]
        if top / len(t) >= 0.6:  # e.g. "jarvis jarvis jarvis jarvis ..."
            return True
    return False


def is_echo(text: str, last_reply: str) -> bool:
    """True if (nearly) everything heard was just said by JARVIS a moment ago."""
    t, r = _tokens(text), set(_tokens(last_reply))
    if not t or not r:
        return False
    return len(t) >= 2 and sum(1 for w in t if w in r) / len(t) >= 0.75
