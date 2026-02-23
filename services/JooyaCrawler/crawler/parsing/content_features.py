from __future__ import annotations
import re
from collections import Counter

WORD_RE = re.compile(r"[\w\u200c]+", re.UNICODE)

def extract_content_features(
    *,
    text: str,
    html_length: int,
) -> dict[str, float | int]:
    features: dict[str, float | int] = {}

    text_length = len(text)
    features["text_length"] = text_length
    features["html_length"] = html_length

    if not text or html_length <= 0:
        return features

    features["text_html_ratio"] = text_length / html_length

    words = WORD_RE.findall(text)
    word_count = len(words)
    features["word_count"] = word_count

    if word_count:
        # تبدیل ی/ک عربی به فارسی برای دقت بیشتر آمار
        normalized_words = [
            w.replace('ي', 'ی').replace('ك', 'ک')
            for w in words
        ]

        unique_words = set(normalized_words)
        counts = Counter(normalized_words)

        features["unique_word_ratio"] = len(unique_words) / word_count

        most_common = counts.most_common(1)[0][1]
        features["repetition_penalty"] = most_common / word_count

    else:
        features["unique_word_ratio"] = 0.0
        features["repetition_ratio"] = 0.0

    # longest block (paragraph-based)
    blocks = [len(p.strip()) for p in text.split("\n") if p.strip()]
    features["longest_block"] = max(blocks) if blocks else 0

    # short word ratio
    short_words = sum(1 for w in words if len(w) <= 3)
    features["short_word_ratio"] = short_words / word_count if word_count else 0.0

    return features
