from __future__ import annotations
import re
from collections import Counter

# Keep constants
MIN_TEXT_LEN = 300
MIN_LONGEST_BLOCK = 250
URL_BLACKLIST = ("/feeds", "/rss", "/sitemap", "/category", "/tag", "/search", "/page/")
DIACRITICS_RE = re.compile(r"[\u064b-\u065f\u0670\u0640]")

def _normalize_for_unique_words(text: str) -> str:
    if not text:
        return ""
    normalized = text.lower()
    normalized = normalized.replace("ي", "ی").replace("ك", "ک")
    normalized = DIACRITICS_RE.sub("", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized

def _is_persian_dominant(text: str) -> bool:
    if not text:
        return False
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return False
    persian_letters = [ch for ch in letters if "\u0600" <= ch <= "\u08ff"]
    return (len(persian_letters) / len(letters)) >= 0.4

def evaluate_content_quality(
    text: str,
    html_length: int | None = None,
    link_density: float | None = None,
    url: str = "",
    html: str | None = None,
) -> dict[str, object]:
    """
    Pure Logic: Calculates metrics based on PRE-EXTRACTED text and stats.
    Does NOT parse HTML anymore.
    """
    text = text or ""

    # Backward-compatibility path for callers that still provide raw HTML.
    if html_length is None and html is not None:
        html_length = len(html)

    if link_density is None and html is not None:
        from crawler.parsing.html_extractor import process_page_sync

        link_density = process_page_sync(html=html, base_url=url).link_density

    html_length = html_length or 0
    link_density = link_density or 0.0

    # Basic Stats
    words = [w for w in re.split(r"\s+", text) if w]
    word_count = len(words)
    text_length = len(text)

    # Block Analysis
    parts = re.split(r"(?:\n\n|\.)", text)
    longest_block = max((len(p.strip()) for p in parts if p.strip()), default=0)

    # Repetition
    lines = [ln.strip().lower() for ln in re.split(r"\n+", text) if ln.strip()]
    repetition_penalty = 0.0
    if lines:
        counter = Counter(line for line in lines if len(line) <= 80)
        repeated = sum(count for count in counter.values() if count > 2)
        repetition_penalty = min(repeated / len(lines), 1.0)

    # Word Uniqueness
    normalized_text = _normalize_for_unique_words(text)
    normalized_words = [w for w in re.split(r"\s+", normalized_text) if w]
    unique_word_ratio = len(set(normalized_words)) / len(normalized_words) if normalized_words else 0.0

    # Short Words
    short_words = sum(1 for w in words if len(w) <= 2)
    short_word_ratio = short_words / len(words) if words else 0.0

    boilerplate_ratio = text_length / html_length if html_length > 0 else 0.0
    is_persian = _is_persian_dominant(text)
    is_blacklisted = any(s in url.lower() for s in URL_BLACKLIST)

    # Scoring Logic
    score = 0
    if text_length >= MIN_TEXT_LEN:
        score += 20
    if text_length >= 1000:
        score += 10
    if longest_block >= MIN_LONGEST_BLOCK:
        score += 20
    if link_density < 0.15:
        score += 20
    elif link_density < 0.3:
        score += 10
    if repetition_penalty < 0.2:
        score += 15
    if not is_blacklisted:
        score += 15

    # Boilerplate ratio contribution (conservative)
    if html_length > 0:
        if boilerplate_ratio >= 0.2:
            score += 5
        elif boilerplate_ratio < 0.1:
            score -= 10

    if is_persian and short_word_ratio > 0.55:
        score -= 10

    quality = "MEDIUM"
    if score >= 70:
        quality = "HIGH"

    # Fail conditions
    if (text_length < MIN_TEXT_LEN or
            link_density > 0.4 or
            repetition_penalty > 0.4 or
            (is_blacklisted and score < 50)):
        quality = "LOW"

    return {
        "content_score": score,
        "content_quality": quality,
        "link_density": link_density,
        "html_length": html_length,
        "word_count": word_count,
        "text_length": text_length,
        "longest_block": longest_block,
        "repetition_penalty": repetition_penalty,
        "unique_word_ratio": unique_word_ratio,
        "short_word_ratio": short_word_ratio,
        "boilerplate_ratio": boilerplate_ratio,
        "is_feed_or_category": is_blacklisted,
        "is_persian": is_persian
    }
