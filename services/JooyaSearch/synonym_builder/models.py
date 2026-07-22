"""
models.py — مدل‌های داده مرکزی
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Set
import uuid


class POS(str, Enum):
    """Part of speech"""
    N   = "n"    # اسم
    V   = "v"    # فعل
    ADJ = "adj"  # صفت
    ADV = "adv"  # قید
    PN  = "pn"   # اسم خاص
    UNK = "?"    # نامشخص


@dataclass
class SynonymGroup:
    """
    یک گروه مترادف.
    هر گروه شامل مجموعه‌ای از کلمات هم‌معنی است.
    """
    words:      Set[str] = field(default_factory=set)
    sources:    Set[str] = field(default_factory=set)
    priority:   int      = 0
    pos:        POS      = POS.UNK
    definition: Optional[str] = None
    group_id:   str      = field(default_factory=lambda: uuid.uuid4().hex[:8])

    def __post_init__(self) -> None:
        # Remove blank entries on construction
        self.words   = {w.strip() for w in self.words   if w and w.strip()}
        self.sources = {s.strip() for s in self.sources if s and s.strip()}

    # ── Mutation ──────────────────────────────────────────────────────────────

    def add_word(self, word: str) -> bool:
        """Add a word; returns True if it was new."""
        w = word.strip()
        if not w:
            return False
        added = w not in self.words
        self.words.add(w)
        return added

    def add_source(self, source: str) -> None:
        self.sources.add(source.strip())

    # ── Merge ─────────────────────────────────────────────────────────────────

    def merge_with(self, other: "SynonymGroup") -> "SynonymGroup":
        """Return a new SynonymGroup that is the union of self and other."""
        return SynonymGroup(
            words      = self.words | other.words,
            sources    = self.sources | other.sources,
            priority   = max(self.priority, other.priority),
            pos        = self.pos if self.pos != POS.UNK else other.pos,
            definition = self.definition or other.definition,
            group_id   = self.group_id,
        )

    # ── Queries ───────────────────────────────────────────────────────────────

    def is_valid(self, min_words: int = 2) -> bool:
        return len(self.words) >= min_words

    def sorted_words(self) -> list[str]:
        """Return words sorted lexicographically (stable for output)."""
        return sorted(self.words)

    # ── Dunder ────────────────────────────────────────────────────────────────

    def __len__(self) -> int:
        return len(self.words)

    def __repr__(self) -> str:
        sample = list(self.words)[:3]
        more   = f"+{len(self.words)-3}" if len(self.words) > 3 else ""
        return (
            f"SynonymGroup({sample}{more}, "
            f"p={self.priority}, src={self.sources})"
        )

    def __hash__(self) -> int:
        return hash(self.group_id)
