"""
exporter.py — خروجي گروه‌هاي مترادف در فرمت‌هاي مختلف
=========================================================
فرمت اصلي (TXT):
  هر سطر = يک گروه مترادف
  کلمات با Tab از هم جدا مي‌شوند.
  مرتب‌سازي: اول بر اساس اولويت منبع، بعد تعداد کلمات.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

from config import SYNONYM_SEPARATOR
from models import SynonymGroup
from utils.logger import get_logger

logger = get_logger(__name__)


class SynonymExporter:
    """
    Exports a list of SynonymGroup objects to multiple formats.

    Usage::

        exporter = SynonymExporter(merged_groups)
        exporter.to_txt(Path("output/synonyms.txt"))
        exporter.to_json(Path("output/synonyms.json"))
    """

    def __init__(self, groups: List[SynonymGroup]) -> None:
        # Sort: high priority first, then more words first
        self.groups = sorted(groups, key=lambda g: (-g.priority, -len(g.words)))

    # ── Main deliverable ──────────────────────────────────────────────────────

    def to_txt(self, path: Path) -> None:
        """
        Write the primary output file.
        One synonym group per line; words separated by tab.

        Example::

            خانه	منزل	سرا	مسکن
            رایانه	کامپیوتر
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        lines: List[str] = []
        for grp in self.groups:
            words = grp.sorted_words()
            if len(words) >= 2:
                lines.append(SYNONYM_SEPARATOR.join(words))

        text = "\n".join(lines)
        path.write_text(text + "\n", encoding="utf-8")
        logger.info(f"✓ TXT  → {path}  ({len(lines):,} گروه)")

    # ── Secondary formats ─────────────────────────────────────────────────────

    def to_json(self, path: Path) -> None:
        """Export to structured JSON."""
        path.parent.mkdir(parents=True, exist_ok=True)
        records: List[Dict[str, Any]] = []
        for i, grp in enumerate(self.groups, 1):
            words = grp.sorted_words()
            if len(words) < 2:
                continue
            records.append({
                "id":         i,
                "words":      words,
                "count":      len(words),
                "sources":    sorted(grp.sources),
                "priority":   grp.priority,
                "pos":        grp.pos.value,
                "definition": grp.definition,
            })
        payload = {
            "total":  len(records),
            "groups": records,
        }
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        logger.info(f"✓ JSON → {path}")

    def to_csv(self, path: Path) -> None:
        """Export to CSV (word1, word2, …, word_n) — one row per group."""
        path.parent.mkdir(parents=True, exist_ok=True)
        rows: List[List[str]] = [grp.sorted_words() for grp in self.groups
                                  if len(grp.words) >= 2]
        max_cols = max((len(r) for r in rows), default=0)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            # Header
            writer.writerow([f"word_{i+1}" for i in range(max_cols)])
            for row in rows:
                writer.writerow(row)
        logger.info(f"✓ CSV  → {path}  ({len(rows):,} rows)")

    # ── Stats helper ──────────────────────────────────────────────────────────

    def stats(self) -> Dict[str, Any]:
        valid = [g for g in self.groups if len(g.words) >= 2]
        all_words = {w for g in valid for w in g.words}
        source_counts: Dict[str, int] = {}
        for g in valid:
            for s in g.sources:
                source_counts[s] = source_counts.get(s, 0) + 1
        return {
            "total_groups":       len(valid),
            "total_unique_words": len(all_words),
            "avg_group_size":     (
                sum(len(g.words) for g in valid) / len(valid)
                if valid else 0
            ),
            "largest_group":      max((len(g.words) for g in valid), default=0),
            "source_contribution": source_counts,
        }
