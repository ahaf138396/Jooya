"""
extractors/csv_extractor.py — استخراج از فايل‌هاي CSV/JSON
============================================================
از فرهنگ‌هاي متن‌باز فارسي (CSV/JSON) گروه‌هاي مترادف استخراج مي‌کند.

فرمت‌هاي پشتيباني‌شده:
  A) JSON با ساختار:
     [{"word": "خانه", "synonyms": ["منزل", "سرا"]}, ...]

  B) CSV با ستون‌هاي:
     word , synonyms (pipe-separated) [, pos] [, definition]

  C) JSON با ساختار گروه:
     {"groups": [{"words": [...], "priority": 4}, ...]}

فايل‌ها در data/csv/ قرار مي‌گيرند.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List

from config import CSV_DIR
from extractors import BaseExtractor
from loaders import discover_files, iter_csv, safe_load_json
from models import SynonymGroup
from normalize import normalize_word
from utils.logger import get_logger

logger = get_logger(__name__)


def _words_from_pipe(raw: str) -> list[str]:
    """Split pipe-separated words and normalise each."""
    parts = [normalize_word(p) for p in raw.split("|")]
    return [p for p in parts if p]


def _load_json_format_a(data: list) -> List[SynonymGroup]:
    """Format A: list of {word, synonyms: [...]}."""
    groups: List[SynonymGroup] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        head    = normalize_word(item.get("word", "") or "")
        raw_syn = item.get("synonyms", []) or []
        syns    = [normalize_word(s) for s in raw_syn if s]
        syns    = [s for s in syns if s]
        if head:
            all_words = [head] + syns
        else:
            all_words = syns
        if len(set(all_words)) >= 2:
            groups.append(SynonymGroup(words=set(all_words)))
    return groups


def _load_json_format_b(data: dict) -> List[SynonymGroup]:
    """Format B: {"groups": [{words: [...], priority?: int}, ...]}."""
    groups: List[SynonymGroup] = []
    for item in data.get("groups", []):
        words = [normalize_word(w) for w in item.get("words", []) if w]
        words = [w for w in words if w]
        if len(set(words)) >= 2:
            p = int(item.get("priority", 4))
            groups.append(SynonymGroup(words=set(words), priority=p))
    return groups


def _load_csv_file(path: Path) -> List[SynonymGroup]:
    """Parse CSV: word , synonyms_pipe [, pos] [, definition]."""
    groups: List[SynonymGroup] = []
    # Auto-detect delimiter
    with open(path, encoding="utf-8") as f:
        sample = f.read(512)
    delimiter = "\t" if "\t" in sample else ","

    for row in iter_csv(path, delimiter=delimiter, skip_header=True):
        if not row:
            continue
        head = normalize_word(row[0]) if row else None
        syns: list[str] = []
        if len(row) > 1:
            syns = _words_from_pipe(row[1])
        all_words = ([head] if head else []) + syns
        unique = list(dict.fromkeys(w for w in all_words if w))
        if len(unique) >= 2:
            groups.append(SynonymGroup(words=set(unique)))
    return groups


class CSVExtractor(BaseExtractor):
    """
    Extracts synonym groups from CSV and JSON dictionary files in data/csv/.
    """

    source_name = "csv"
    priority    = 4

    def __init__(self, data_dir: Path = CSV_DIR) -> None:
        self.data_dir = data_dir

    def extract(self) -> List[SynonymGroup]:
        if not self.data_dir.exists():
            logger.warning(
                f"[CSV] پوشه وجود ندارد: {self.data_dir}\n"
                "       فايل‌هاي فرهنگ متن‌باز را در data/csv/ قرار دهيد."
            )
            return []

        all_groups: List[SynonymGroup] = []

        # ── JSON files ────────────────────────────────────────────────────────
        for path in discover_files(self.data_dir, (".json",)):
            data = safe_load_json(path)
            if data is None:
                continue
            if isinstance(data, list):
                groups = _load_json_format_a(data)
            elif isinstance(data, dict) and "groups" in data:
                groups = _load_json_format_b(data)
            else:
                logger.warning(f"[CSV] فرمت JSON ناشناخته: {path.name}")
                continue
            logger.debug(f"[CSV] {path.name} → {len(groups)} گروه")
            all_groups.extend(groups)

        # ── CSV / TSV files ───────────────────────────────────────────────────
        for path in discover_files(self.data_dir, (".csv", ".tsv", ".txt")):
            try:
                groups = _load_csv_file(path)
                logger.debug(f"[CSV] {path.name} → {len(groups)} گروه")
                all_groups.extend(groups)
            except Exception as e:
                logger.warning(f"[CSV] خطا در {path.name}: {e}")

        for g in all_groups:
            g.sources  = {"csv"}
            g.priority = self.priority

        logger.info(f"[CSV] مجموع: {len(all_groups)} گروه")
        return all_groups
