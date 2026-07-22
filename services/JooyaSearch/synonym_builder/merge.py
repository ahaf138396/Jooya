"""
merge.py — ادغام گروه‌هاي مترادف با الگوريتم Union-Find
==========================================================
اگر منبع A بگويد {خانه، منزل} و منبع B بگويد {منزل، مسکن}،
نتيجه نهايي {خانه، منزل، مسکن} خواهد بود.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Set

from models import SynonymGroup, POS
from normalize import normalize_for_key, normalize_word
from utils.logger import get_logger

logger = get_logger(__name__)


# ── Union-Find ────────────────────────────────────────────────────────────────

class _UF:
    """Path-compressed, rank-based Union-Find."""

    def __init__(self) -> None:
        self._parent: Dict[str, str] = {}
        self._rank:   Dict[str, int] = {}

    def find(self, x: str) -> str:
        if x not in self._parent:
            self._parent[x] = x
            self._rank[x]   = 0
        if self._parent[x] != x:
            self._parent[x] = self.find(self._parent[x])   # path compression
        return self._parent[x]

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self._rank[ra] < self._rank[rb]:
            ra, rb = rb, ra
        self._parent[rb] = ra
        if self._rank[ra] == self._rank[rb]:
            self._rank[ra] += 1

    def connected(self, a: str, b: str) -> bool:
        return self.find(a) == self.find(b)

    @property
    def nodes(self) -> Set[str]:
        return set(self._parent.keys())


# ── Merger ────────────────────────────────────────────────────────────────────

class SynonymMerger:
    """
    Collects SynonymGroup objects from multiple sources and merges them.

    Workflow::

        merger = SynonymMerger()
        for group in extractor.extract():
            merger.add_group(group)
        results = merger.get_merged_groups()
    """

    def __init__(self) -> None:
        self._uf = _UF()
        # key → SynonymGroup metadata  (key = normalize_for_key result)
        self._meta:    Dict[str, SynonymGroup] = {}
        # key → canonical display form (first normalised word seen)
        self._display: Dict[str, str]          = {}

    # ── Ingest ────────────────────────────────────────────────────────────────

    def add_group(self, group: SynonymGroup) -> None:
        """Register one synonym group into the Union-Find."""
        keys: List[str] = []
        for raw_word in group.words:
            key     = normalize_for_key(raw_word)
            display = normalize_word(raw_word)
            if not key or not display:
                continue
            keys.append(key)
            if key not in self._display:
                self._display[key] = display

        if len(keys) < 2:
            return          # nothing to union

        # Union all words in this group
        pivot = keys[0]
        for k in keys[1:]:
            self._uf.union(pivot, k)

        # Store metadata on the root
        root = self._uf.find(pivot)
        if root not in self._meta:
            self._meta[root] = SynonymGroup(
                sources  = set(group.sources),
                priority = group.priority,
                pos      = group.pos,
                definition = group.definition,
            )
        else:
            meta = self._meta[root]
            meta.sources.update(group.sources)
            meta.priority   = max(meta.priority, group.priority)
            if meta.definition is None:
                meta.definition = group.definition
            if meta.pos == POS.UNK and group.pos != POS.UNK:
                meta.pos = group.pos

    # ── Extract ───────────────────────────────────────────────────────────────

    def get_merged_groups(self) -> List[SynonymGroup]:
        """
        Compute connected components and return the list of merged
        SynonymGroup objects (sorted by priority desc, word-count desc).
        """
        # Build root → [display words] mapping
        root_words: Dict[str, List[str]] = {}
        for key in self._uf.nodes:
            root = self._uf.find(key)
            root_words.setdefault(root, []).append(
                self._display.get(key, key)
            )

        result: List[SynonymGroup] = []
        for root, words in root_words.items():
            if len(words) < 2:
                continue
            meta = self._meta.get(root, SynonymGroup())
            grp  = SynonymGroup(
                words      = set(words),
                sources    = set(meta.sources),
                priority   = meta.priority,
                pos        = meta.pos,
                definition = meta.definition,
            )
            result.append(grp)

        result.sort(key=lambda g: (-g.priority, -len(g.words)))
        logger.info(f"ادغام کامل شد — {len(result):,} گروه مترادف")
        return result

    @property
    def word_count(self) -> int:
        return len(self._uf.nodes)
