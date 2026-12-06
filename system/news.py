"""Read current headlines from public RSS feeds; no credentials or persistence."""
from __future__ import annotations
import re
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

FEEDS = {
    "WORLD": "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en",
    "ISRAEL": "https://news.google.com/rss?hl=he&gl=IL&ceid=IL:he",
}
FALLBACK = "https://feeds.bbci.co.uk/news/rss.xml?edition=int"
MAX_BYTES = 1_500_000

def _parse(data: bytes, limit: int = 8) -> list[dict]:
    root = ET.fromstring(data)
    items = []
    for node in root.findall(".//item"):
        title = re.sub(r"\s+", " ", (node.findtext("title") or "")).strip()
        link = (node.findtext("link") or "").strip()
        source_node = node.find("source")
        source = (source_node.text if source_node is not None else "") or ""
        pub = (node.findtext("pubDate") or "").strip()
        if not source and " - " in title:
            title, source = title.rsplit(" - ", 1)
        if not title or not link.startswith("https://"):
            continue
        try:
            published = parsedate_to_datetime(pub).astimezone().strftime("%b %d · %H:%M")
        except (ValueError, TypeError, OverflowError):
            published = pub[:40]
        items.append({"title": title, "source": source or "Google News", "published": published, "url": link})
        if len(items) >= limit:
            break
    return items

def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "JARVIS-Desktop/1.0 (RSS reader)"})
    with urllib.request.urlopen(request, timeout=8) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("RSS response exceeded size limit")
    return data

def fetch_headlines(category: str = "WORLD", limit: int = 8) -> dict:
    category = "ISRAEL" if category.upper() == "ISRAEL" else "WORLD"
    try:
        entries = _parse(_get(FEEDS[category]), limit)
        if entries:
            return {"category": category, "items": entries, "feed": "Google News", "error": ""}
        raise ValueError("No headlines in feed")
    except Exception as primary_error:
        try:
            entries = _parse(_get(FALLBACK), limit)
            if entries:
                return {"category": category, "items": entries, "feed": "BBC News", "error": ""}
        except Exception:
            pass
        return {"category": category, "items": [], "feed": "", "error": f"News feeds are unavailable: {str(primary_error)[:180]}"}
