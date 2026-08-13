from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse
import re

from loguru import logger

try:
    import tldextract
except ImportError:  # pragma: no cover
    tldextract = None

from crawler.parsing.domain_profiles import canonicalization_profile_for_domain


TRACKING_QUERY_KEYS = {
    "fbclid",
    "gclid",
    "msclkid",
    "ref",
    "sessionid",
    "yclid",
}

TRACKING_QUERY_KEY_PREFIXES = (
    "mc_",
    "utm_",
)

_DEFAULT_PORTS = {"http": 80, "https": 443}
_MULTI_PART_PUBLIC_SUFFIXES = {"co.ir", "com.au", "net.au", "org.au", "co.uk", "org.uk", "ac.ir", "gov.ir"}


def _normalize_domain(domain: str) -> str:
    if not domain:
        return ""
    try:
        return domain.encode("idna").decode("ascii").lower()
    except UnicodeError:
        return domain.lower()


def _is_tracking_key(key: str) -> bool:
    key_lower = key.lower()
    if key_lower in TRACKING_QUERY_KEYS:
        return True
    return any(key_lower.startswith(prefix) for prefix in TRACKING_QUERY_KEY_PREFIXES)


def _is_kept_by_profile(key: str, domain: str) -> bool:
    profile = canonicalization_profile_for_domain(domain)
    key_lower = key.lower()
    if key_lower in profile.keep_query_keys:
        return True
    return any(key_lower.startswith(prefix) for prefix in profile.keep_query_prefixes)


def _normalize_query(query: str, domain: str) -> str:
    query_pairs = parse_qsl(query, keep_blank_values=True)
    filtered_pairs: list[tuple[str, str]] = []
    removed_keys: list[str] = []

    for key, value in query_pairs:
        if _is_tracking_key(key) and not _is_kept_by_profile(key, domain):
            removed_keys.append(key)
            continue
        filtered_pairs.append((key, value))

    if removed_keys:
        logger.debug(
            "Removed tracking params for domain {}: {}",
            domain,
            ", ".join(removed_keys),
        )

    sorted_pairs = sorted(filtered_pairs, key=lambda pair: (pair[0], pair[1]))
    return urlencode(sorted_pairs, doseq=True)


def _normalize_path(path: str) -> str:
    clean_path = path or "/"
    clean_path = re.sub(r"/{2,}", "/", clean_path)
    if clean_path != "/" and clean_path.endswith("/"):
        clean_path = clean_path[:-1]
    return clean_path


def _normalize_netloc(parsed) -> str:
    host = _normalize_domain(parsed.hostname or "")
    if not host:
        return ""
    if host.startswith("www."):
        host = host[4:]

    try:
        port = parsed.port
    except ValueError:
        return host

    default_port = _DEFAULT_PORTS.get(parsed.scheme.lower())
    if port and port != default_port:
        return f"{host}:{port}"
    return host


def normalize_url(base_url: str, link: str) -> str | None:

    """نرمال‌سازی لینک‌های نسبی یا دارای پارامتر"""
    try:
        raw_link = link.strip()
        if raw_link.startswith("//"):
            base_scheme = urlparse(base_url).scheme or "http"
            raw_link = f"{base_scheme}:{raw_link}"

        url = urljoin(base_url, raw_link)
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return None

        netloc = _normalize_netloc(parsed)
        profile_domain = _normalize_domain(parsed.hostname or "")
        if profile_domain.startswith("www."):
            profile_domain = profile_domain[4:]
        clean_query = _normalize_query(parsed.query, profile_domain)
        path = _normalize_path(parsed.path)

        parsed = parsed._replace(
            path=path,
            netloc=netloc,
            query=clean_query,
            fragment="",
        )

        return urlunparse(parsed)

    except Exception:
        return None


def is_same_domain(url1: str, url2: str) -> bool:
    p1, p2 = urlparse(url1), urlparse(url2)
    return _normalize_netloc(p1) == _normalize_netloc(p2)


def get_registered_domain(url: str) -> str:
    """Return the registrable domain so subdomains share one crawl budget.

    Uses tldextract for public-suffix aware grouping (for example,
    news.example.co.ir and cdn.example.co.ir both resolve to example.co.ir).
    Falls back to normalized host when tldextract is unavailable.
    """
    try:
        parsed = urlparse(url)
        host = _normalize_domain(parsed.hostname or "")
        if host.startswith("www."):
            host = host[4:]
        if not host:
            return ""

        if tldextract is not None:
            extracted = tldextract.extract(host)
            if extracted.domain and extracted.suffix:
                return f"{extracted.domain}.{extracted.suffix}"
            return host

        labels = host.split(".")
        if len(labels) <= 2:
            return host
        suffix = ".".join(labels[-2:])
        if len(labels) >= 3 and suffix in _MULTI_PART_PUBLIC_SUFFIXES:
            return ".".join(labels[-3:])
        return ".".join(labels[-2:])
    except Exception:
        return ""


def get_domain(url: str) -> str:
    return get_registered_domain(url)
