from crawler.parsing.content_features import extract_content_features
from crawler.parsing.html_extractor import ExtractionResult


def _compute_non_linguistic_char_ratio(text: str) -> float:
    if not text:
        return 0.0

    non_linguistic = 0
    for ch in text:
        if ch.isspace():
            continue
        if ch.isalpha() or ch.isdigit() or ("\u0600" <= ch <= "\u06FF"):
            continue
        non_linguistic += 1

    visible_chars = sum(1 for ch in text if not ch.isspace())
    return non_linguistic / max(visible_chars, 1)


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _compute_language_signals(text: str) -> tuple[float, float, float, float]:
    if not text:
        return 0.0, 0.0, 0.0, 0.0

    visible_chars = [ch for ch in text if not ch.isspace()]
    visible_count = max(len(visible_chars), 1)
    persian_chars = sum(1 for ch in visible_chars if "\u0600" <= ch <= "\u06FF")
    persian_char_ratio = persian_chars / visible_count

    tokens = [tok for tok in text.split() if tok.strip()]
    if tokens:
        pure_tokens = 0
        for token in tokens:
            alpha_chars = [ch for ch in token if ch.isalpha()]
            if not alpha_chars:
                continue
            persian_in_token = sum(1 for ch in alpha_chars if "\u0600" <= ch <= "\u06FF")
            if (persian_in_token / len(alpha_chars)) >= 0.7:
                pure_tokens += 1
        token_purity = pure_tokens / len(tokens)
    else:
        token_purity = 0.0

    script_chars = [ch for ch in text if ch.isalpha()]
    if script_chars:
        persian_script_chars = sum(1 for ch in script_chars if "\u0600" <= ch <= "\u06FF")
        latin_script_chars = sum(1 for ch in script_chars if "A" <= ch <= "z")
        other_script_chars = max(len(script_chars) - persian_script_chars - latin_script_chars, 0)
        dominant_script_count = max(persian_script_chars, latin_script_chars, other_script_chars)
        script_consistency = dominant_script_count / len(script_chars)
    else:
        script_consistency = 0.0

    language_confidence = (
        (0.5 * persian_char_ratio)
        + (0.3 * token_purity)
        + (0.2 * script_consistency)
    )

    return (
        _clamp(persian_char_ratio),
        _clamp(token_purity),
        _clamp(script_consistency),
        _clamp(language_confidence),
    )


def build_quality_features(
    result: ExtractionResult,
    url: str,
) -> dict[str, float | int | bool | str]:
    features: dict[str, float | int | bool | str] = {}
    features["url"] = url

    # content-based
    # content-based
    features.update(
        extract_content_features(
            text=result.text,
            html_length=result.html_length,
        )
    )

    # structural
    features["link_density"] = result.link_density
    ul_count, li_ratio = result.list_stats
    features["ul_count"] = ul_count
    features["li_link_ratio"] = li_ratio
    features["title_length"] = len(result.title)
    features["meta_desc_length"] = len(result.meta_description)

    features["has_canonical"] = bool(result.canonical)
    features["text_length"] = result.text_length

    persian_char_ratio, token_purity, script_consistency, language_confidence = _compute_language_signals(
        result.text
    )
    features["persian_char_ratio"] = persian_char_ratio
    features["language_token_purity"] = token_purity
    features["language_script_consistency"] = script_consistency
    features["language_confidence"] = language_confidence
    features["is_persian"] = features["persian_char_ratio"] > 0.2
    features["non_linguistic_char_ratio"] = _compute_non_linguistic_char_ratio(result.text)

    features["text_html_ratio"] = result.text_length / max(result.html_length, 1)
    if result.sentence_total_count > 0:
        sentence_drop_rate = 1.0 - (result.sentence_kept_count / result.sentence_total_count)
    else:
        sentence_drop_rate = 0.0
    features["sentence_drop_rate"] = max(0.0, min(1.0, sentence_drop_rate))

    ml_attempts = int(result.ml_block_attempted) + int(result.ml_sentence_attempted)
    ml_fallbacks = int(result.ml_block_fallback_used) + int(result.ml_sentence_fallback_used)
    features["ml_fallback_rate"] = (ml_fallbacks / ml_attempts) if ml_attempts else 0.0
    features["ml_fallback_count"] = ml_fallbacks
    features["extraction_method"] = result.extraction_method

    confidence_scores = result.block_ensemble_scores or []
    heuristic_scores = result.block_heuristic_scores or []
    ml_probabilities = result.block_ml_probabilities or []

    if confidence_scores:
        sorted_conf = sorted(confidence_scores, reverse=True)
        top1 = sorted_conf[0]
        top2 = sorted_conf[1] if len(sorted_conf) > 1 else 0.0
        mean_conf = sum(confidence_scores) / len(confidence_scores)
        variance_conf = sum((score - mean_conf) ** 2 for score in confidence_scores) / len(confidence_scores)
    else:
        top1 = 0.0
        top2 = 0.0
        variance_conf = 0.0

    features["extraction_confidence_top1"] = top1
    features["quality_confidence"] = top1
    features["extraction_confidence_gap_top1_top2"] = top1 - top2
    features["extraction_confidence_variance"] = variance_conf
    features["extraction_confidence_block_count"] = len(confidence_scores)

    if heuristic_scores:
        features["heuristic_confidence_top1"] = max(heuristic_scores)
    else:
        features["heuristic_confidence_top1"] = 0.0

    if ml_probabilities:
        features["ml_confidence_top1"] = max(ml_probabilities)
        features["ml_confidence_mean"] = sum(ml_probabilities) / len(ml_probabilities)
    else:
        features["ml_confidence_top1"] = 0.0
        features["ml_confidence_mean"] = 0.0

    return features
