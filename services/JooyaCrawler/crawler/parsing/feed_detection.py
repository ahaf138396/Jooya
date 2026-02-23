from __future__ import annotations

import re
from typing import Optional


FEED_KEYWORDS = ("rss", "atom", "feed", "xml", "rdf", "sitemap")


def is_feed_url(url: str) -> bool:
    """Lightweight URL heuristics for feeds/sitemaps before parsing content."""
    lowered = url.lower()
    if any(lowered.endswith(ext) for ext in (".rss", ".atom", ".xml", ".rdf")):
        return True
    if any(part in lowered for part in ("/feed", "/feeds/", "sitemap.xml")):
        return True
    return any(keyword in lowered for keyword in FEED_KEYWORDS)


def looks_like_feed(body: str, content_type: Optional[str] = None) -> bool:
    """Detect RSS/Atom feeds using MIME type and structural hints."""
    if not body:
        return False

    if content_type:
        lowered = content_type.lower()
        if any(feed_type in lowered for feed_type in ("rss", "atom", "xml", "rdf")):
            return True

    # Fast inspection of the beginning of the document to avoid full parsing.
    head = body[:1000].lower()
    if head.lstrip().startswith("<?xml"):
        if any(tag in head for tag in ("<rss", "<feed", "<rdf")):
            return True

    if "<channel" in head and "<item" in head:
        return True

    return bool(re.search(r"<(rss|feed|rdf)\b", head))
