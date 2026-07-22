"""
variant.py — تولید واریانت‌های نوشتاری فارسی
===============================================
برای هر کلمه، شکل‌های جایگزین ممکن را تولید مي‌کند
تا در فرآيند ادغام در نظر گرفته شوند.
"""
from __future__ import annotations

from typing import Generator

from normalize import ZWNJ, normalize_word

# ── Public API ────────────────────────────────────────────────────────────────

def orthographic_variants(word: str) -> Generator[str, None, None]:
    """
    Yield orthographic variants of *word* (normalised form assumed).

    Variants produced:
    1. With/without ZWNJ   (نرم‌افزار ↔ نرمافزار)
    2. ه vs ة at word-end
    3. ا vs آ at word-start (limited)
    """
    base = normalize_word(word)
    if not base:
        return

    yield base

    # ── ZWNJ variants ────────────────────────────────────────────────────────
    no_zwnj = base.replace(ZWNJ, "")
    if no_zwnj != base:
        yield no_zwnj
        # also space-separated
        yield base.replace(ZWNJ, " ")

    # ── ه / ة at end ─────────────────────────────────────────────────────────
    if base.endswith("ه"):
        yield base[:-1] + "ة"
    elif base.endswith("ة"):
        yield base[:-1] + "ه"

    # ── ا / آ at start ────────────────────────────────────────────────────────
    if base.startswith("آ"):
        yield "ا" + base[1:]
    elif base.startswith("ا") and len(base) > 1:
        yield "آ" + base[1:]


def expand_group_variants(words: list[str]) -> list[str]:
    """
    Return words + all their orthographic variants (deduplicated, order-stable).
    """
    seen: set[str] = set()
    result: list[str] = []
    for w in words:
        for v in orthographic_variants(w):
            if v and v not in seen:
                seen.add(v)
                result.append(v)
    return result
