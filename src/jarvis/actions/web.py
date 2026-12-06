"""Small web helpers: resolve the first YouTube video for a query (no API key, no cookies stored)."""
from __future__ import annotations

import re
import urllib.parse
from typing import Callable

_VIDEO_RE = re.compile(r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})"')
_ANY_VIDEO_RE = re.compile(r'"videoId":"([A-Za-z0-9_-]{11})"')


def youtube_results_url(query: str) -> str:
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)


def first_youtube_video(query: str, fetch: Callable[[str], str] | None) -> str | None:
    """Return a watch URL for the first real video result, or None (caller falls back to the results page)."""
    if not fetch:
        return None
    try:
        # sp=EgIQAQ%3D%3D limits results to videos (skips channels/playlists/ads shelves).
        html = fetch(youtube_results_url(query) + "&sp=EgIQAQ%253D%253D")
    except Exception:
        return None
    if not isinstance(html, str):
        return None
    m = _VIDEO_RE.search(html) or _ANY_VIDEO_RE.search(html)
    return f"https://www.youtube.com/watch?v={m.group(1)}" if m else None
