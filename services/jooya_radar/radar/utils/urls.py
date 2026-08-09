"""URL helper utilities."""
from __future__ import annotations

from urllib.parse import urljoin, urlsplit, urlunsplit


def normalize_url(url: str, base: str | None = None) -> str:
    url_str = str(url) if url is not None else ""
    base_str = str(base) if base is not None else None

    parts = urlsplit(urljoin(base, url) if base else url)
    normalized = parts._replace(fragment="")
    return urlunsplit(normalized)


def get_host(url: str) -> str:
    return urlsplit(url).hostname or ""
