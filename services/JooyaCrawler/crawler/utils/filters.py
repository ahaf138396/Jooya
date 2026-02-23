import re
from urllib.parse import urlparse
from crawler.utils.url_utils import get_domain

BLOCKED_EXTENSIONS = (
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
    ".mp4", ".mp3", ".pdf",
    ".zip", ".rar", ".exe", ".apk", ".iso",
    ".tar", ".gz", ".7z",
    ".css", ".js",
)


def is_valid_link(base_domain: str, url: str) -> bool:
    parsed = urlparse(url)

    # فقط http / https
    if parsed.scheme not in ("http", "https"):
        return False

    # لینک‌های مشکوک
    if re.match(r"^(javascript:|mailto:|tel:)", parsed.geturl(), re.I):
        return False

    if not parsed.netloc:
        return False

    # بررسی extension فقط روی path
    path = (parsed.path or "").lower()
    if any(path.endswith(ext) for ext in BLOCKED_EXTENSIONS):
        return False

    # فقط لینک داخلی (subdomain عمداً جدا)
    if get_domain(url) != base_domain:
        return False

    return True
