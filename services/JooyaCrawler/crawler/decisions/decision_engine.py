from urllib.parse import urlparse


DECISION_VERSION = "decision:v3"


HIGH_QUALITY = "HIGH"
MEDIUM_QUALITY = "MEDIUM"
LOW_QUALITY = "LOW"


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


SPAM_SCORE_THRESHOLD = 45
CRITICAL_SPAM_FLAGS = {
    "url_spam_pattern_abuse",
    "keyword_repetition_abuse",
}


def _extract_spam_diagnostics(features: dict) -> tuple[int, list[str]]:
    spam_score = 0.0
    spam_flags: list[str] = []

    repetition_penalty = float(features.get("repetition_penalty", 0.0) or 0.0)
    unique_word_ratio = float(features.get("unique_word_ratio", 1.0) or 1.0)
    if repetition_penalty >= 0.22 or unique_word_ratio <= 0.28:
        spam_flags.append("keyword_repetition_abuse")
        spam_score += _clamp((repetition_penalty - 0.14) * 120, 0, 35)
        spam_score += _clamp((0.4 - unique_word_ratio) * 70, 0, 20)

    link_density = float(features.get("link_density", 0.0) or 0.0)
    li_link_ratio = float(features.get("li_link_ratio", 0.0) or 0.0)
    if link_density >= 0.55 or li_link_ratio >= 0.65:
        spam_flags.append("anchor_to_body_ratio_high")
        spam_score += _clamp((link_density - 0.35) * 80, 0, 22)
        spam_score += _clamp((li_link_ratio - 0.35) * 40, 0, 14)

    non_linguistic_char_ratio = float(features.get("non_linguistic_char_ratio", 0.0) or 0.0)
    if non_linguistic_char_ratio >= 0.22:
        spam_flags.append("non_linguistic_char_ratio_high")
        spam_score += _clamp((non_linguistic_char_ratio - 0.15) * 140, 0, 25)

    url = str(features.get("url", "") or "")
    parsed = urlparse(url)
    path = parsed.path.lower()
    query = parsed.query.lower()
    path_signals = (
        "/search",
        "/tag/",
        "/tags/",
        "/category/",
        "/categories/",
        "/page/",
    )
    query_signals = ("page=", "paged=", "sort=", "filter=", "utm_")
    path_signal_count = sum(path.count(signal) for signal in path_signals)
    query_signal_count = sum(query.count(signal) for signal in query_signals)
    if path_signal_count >= 2 or query_signal_count >= 3:
        spam_flags.append("url_spam_pattern_abuse")
        spam_score += _clamp(path_signal_count * 14 + query_signal_count * 7, 0, 35)

    return int(round(_clamp(spam_score, 0, 100))), sorted(set(spam_flags))


def make_page_decision(*, features: dict) -> dict:
    word_count = int(features.get("word_count", 0) or 0)
    longest_block = int(features.get("longest_block", 0) or 0)
    link_density = float(features.get("link_density", 1.0) or 1.0)

    unique_word_ratio = float(features.get("unique_word_ratio", 0.0) or 0.0)
    repetition_penalty = float(features.get("repetition_penalty", 1.0) or 1.0)
    ul_count = int(features.get("ul_count", 0) or 0)
    li_link_ratio = float(features.get("li_link_ratio", 0.0) or 0.0)
    persian_char_ratio = float(features.get("persian_char_ratio", 0.0) or 0.0)
    meta_desc_length = int(features.get("meta_desc_length", 0) or 0)

    page_kind = str(features.get("page_kind", "article") or "article").lower()

    extraction_conf_top1 = float(features.get("extraction_confidence_top1", 0.0) or 0.0)
    extraction_conf_gap = float(features.get("extraction_confidence_gap_top1_top2", 0.0) or 0.0)
    extraction_conf_var = float(features.get("extraction_confidence_variance", 0.0) or 0.0)

    spam_score, spam_flags = _extract_spam_diagnostics(features)

    has_explicit_language_confidence = "language_confidence" in features
    has_explicit_language_token_purity = "language_token_purity" in features
    language_confidence = float(features.get("language_confidence", persian_char_ratio) or 0.0)
    language_token_purity = float(features.get("language_token_purity", 1.0) or 0.0)
    language_min_confidence = float(features.get("language_purity_min_confidence", 0.35) or 0.35)
    language_policy_mode = str(features.get("language_policy_mode", "downgrade") or "downgrade").strip().lower()

    score = 0.0

    # Core body quality
    score += _clamp(word_count / 12, 0, 25)
    score += _clamp(longest_block / 20, 0, 20)

    # Structure and language quality
    score += _clamp((1 - link_density) * 18, 0, 18)
    score += _clamp(unique_word_ratio * 16, 0, 16)
    score += _clamp(persian_char_ratio * 8, 0, 8)

    # Penalize repetition and list-heavy pages
    score -= _clamp(repetition_penalty * 24, 0, 24)
    score -= _clamp(max(ul_count - 2, 0) * 2.0, 0, 10)
    score -= _clamp(li_link_ratio * 10, 0, 10)

    # Meta description signal (not mandatory, but useful)
    if 70 <= meta_desc_length <= 180:
        score += 5
    elif 20 <= meta_desc_length < 70:
        score += 2
    elif meta_desc_length == 0:
        score -= 2

    if page_kind == "list":
        score -= 6
    elif page_kind == "feed":
        score -= 15

    content_score = int(round(_clamp(score, 0, 100)))

    hard_low = (
        page_kind == "feed"
        or word_count < 80
        or longest_block < 120
        or link_density > 0.7
        or repetition_penalty > 0.75
    )

    if hard_low:
        content_quality = LOW_QUALITY
    elif content_score >= 90:
        content_quality = HIGH_QUALITY
    elif content_score >= 22:
        content_quality = MEDIUM_QUALITY
    else:
        content_quality = LOW_QUALITY

    has_extraction_confidence = any(
        key in features
        for key in (
            "extraction_confidence_top1",
            "extraction_confidence_gap_top1_top2",
            "extraction_confidence_variance",
        )
    )
    low_extraction_confidence = has_extraction_confidence and (
        extraction_conf_top1 < 0.62
        or extraction_conf_gap < 0.08
        or extraction_conf_var < 0.002
    )

    if content_quality == HIGH_QUALITY and low_extraction_confidence:
        content_quality = MEDIUM_QUALITY

    has_critical_spam_flag = any(flag in CRITICAL_SPAM_FLAGS for flag in spam_flags)
    spam_gate_triggered = spam_score >= SPAM_SCORE_THRESHOLD or has_critical_spam_flag
    if spam_gate_triggered:
        content_quality = LOW_QUALITY

    language_gate_triggered = (
        (has_explicit_language_confidence and language_confidence < language_min_confidence)
        or (has_explicit_language_token_purity and language_token_purity < language_min_confidence)
    )

    skip_indexing = content_quality == LOW_QUALITY
    if language_gate_triggered:
        if language_policy_mode == "skip":
            skip_indexing = True
        else:
            if content_quality == HIGH_QUALITY:
                content_quality = MEDIUM_QUALITY
            elif content_quality == MEDIUM_QUALITY:
                content_quality = LOW_QUALITY
            skip_indexing = content_quality == LOW_QUALITY

    return {
        "decision_version": DECISION_VERSION,
        "content_quality": content_quality,
        "content_score": content_score,
        "spam_score": spam_score,
        "spam_flags": spam_flags,
        "spam_gate_threshold": SPAM_SCORE_THRESHOLD,
        "spam_gate_triggered": spam_gate_triggered,
        "language_confidence": _clamp(language_confidence, 0.0, 1.0),
        "language_token_purity": _clamp(language_token_purity, 0.0, 1.0),
        "language_purity_min_confidence": _clamp(language_min_confidence, 0.0, 1.0),
        "language_policy_mode": language_policy_mode,
        "language_gate_triggered": language_gate_triggered,
        "skip_indexing": skip_indexing,
        "page_kind": page_kind,
        "is_feed_or_category": page_kind in {"feed", "list"},
    }
