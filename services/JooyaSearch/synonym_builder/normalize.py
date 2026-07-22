"""
normalize.py — نرمال‌سازی متن فارسی
=====================================
پردازش کامل حروف عربی/فارسی:
  - تبدیل حروف عربی به معادل فارسی (ک، ی، …)
  - حذف اعراب (حرکات)
  - نرمال‌سازی نیم‌فاصله (ZWNJ)
  - نرمال‌سازی اعداد فارسی/عربی به ASCII
  - حذف کشیده (تطویل)
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

# ── Constants ─────────────────────────────────────────────────────────────────

ZWNJ = "\u200C"   # نیم‌فاصله

# Arabic → Persian substitution table
_AR_TO_FA = str.maketrans(
    {
        "\u0643": "\u06A9",  # ك  → ک
        "\u064A": "\u06CC",  # ي  → ی
        "\u0649": "\u06CC",  # ى  → ی  (Alef Maqsura)
        "\u0629": "\u0647",  # ة  → ه  (Ta Marbuta → Ha)
        "\u0624": "\u0648",  # ؤ  → و
        "\u0623": "\u0627",  # أ  → ا
        "\u0625": "\u0627",  # إ  → ا
        "\u0671": "\u0627",  # ٱ  → ا  (Alef Wasla)
        "\u0672": "\u0627",  # ٲ  → ا
        "\u0640": "",        # ـ  → (Tatweel / Kashida)
    }
)

# Arabic-Indic & Extended Arabic-Indic digits → ASCII digits
_DIGIT_MAP = str.maketrans(
    "۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩",
    "01234567890123456789",
)

# Diacritics (harakat) pattern — U+064B … U+065F, U+0670 (Superscript Alef)
_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")

# Multiple whitespace (not ZWNJ)
_MULTI_SPACE = re.compile(r"[ \t\r\n\u00A0\u202F\u3000]+")

# Characters that should never appear in a clean word
_CONTROL = re.compile(r"[\x00-\x1F\x7F\u200B\u200D\uFEFF]")

# Punctuation to strip from word boundaries
_EDGE_PUNCT = re.compile(r"^[\W_]+|[\W_]+$", re.UNICODE)


# ── Public API ────────────────────────────────────────────────────────────────

def normalize_word(word: str) -> Optional[str]:
    """
    Full normalization pipeline for a single Persian token.

    Returns the normalized string, or ``None`` if the result is empty.
    """
    if not word:
        return None

    text = word

    # 1. Unicode canonical composition (NFC)
    text = unicodedata.normalize("NFC", text)

    # 2. Arabic → Persian characters
    text = text.translate(_AR_TO_FA)

    # 3. Strip diacritics
    text = _DIACRITICS.sub("", text)

    # 4. Normalize digits
    text = text.translate(_DIGIT_MAP)

    # 5. Remove zero-width chars except ZWNJ; collapse multiple ZWNJ
    text = _CONTROL.sub("", text)
    text = re.sub(rf"{ZWNJ}+", ZWNJ, text)
    text = text.strip(ZWNJ)

    # 6. Collapse whitespace
    text = _MULTI_SPACE.sub(" ", text)
    text = text.strip()

    return text if text else None


def normalize_text(text: str) -> str:
    """Normalize a multi-word text block; returns empty string on failure."""
    return normalize_word(text) or ""


def strip_punctuation(word: str) -> str:
    """
    Remove leading/trailing punctuation while preserving internal structure
    (e.g. هوش‌مصنوعی).
    """
    return _EDGE_PUNCT.sub("", word).strip()


def clean_word(word: str) -> Optional[str]:
    """strip_punctuation + normalize_word combined."""
    stripped = strip_punctuation(word)
    return normalize_word(stripped)


def are_orthographic_variants(w1: str, w2: str) -> bool:
    """
    Two words are orthographic variants if they differ only by ZWNJ.
    Example: نرم‌افزار  vs  نرمافزار
    """
    n1 = normalize_word(w1)
    n2 = normalize_word(w2)
    if not n1 or not n2:
        return False
    return n1.replace(ZWNJ, "") == n2.replace(ZWNJ, "")


def normalize_for_key(word: str) -> Optional[str]:
    """
    Produce a de-duplicating lookup key:
    same as normalize_word but also strips ZWNJ.
    Used as the Union-Find node key.
    """
    n = normalize_word(word)
    return n.replace(ZWNJ, "") if n else None
