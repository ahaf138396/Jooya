"""
builder.py — نقطه‌ی ورودي اصلي
=================================
اجرا:
    python builder.py
    python builder.py --sources farsnet technology
    python builder.py --sources wikipedia technology --output my_synonyms.txt
    python builder.py --list-sources
    python builder.py --verbose

خروجي اصلي: output/synonyms.txt
  هر سطر = يک گروه مترادف (کلمات با Tab جدا شده‌اند)
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from config import (
    LOG_DIR, OUTPUT_CSV, OUTPUT_JSON, OUTPUT_TXT, SOURCES, STATS_FILE,
)
from exporter import SynonymExporter
from extractors.csv_extractor import CSVExtractor
from extractors.farsnet import FarsNetExtractor
from extractors.technology import TechnologyExtractor
from extractors.wikipedia import WikipediaExtractor
from merge import SynonymMerger
from models import SynonymGroup
from utils.logger import get_logger, setup_logging
from utils.profiler import Profiler


def build_synonyms(
    sources:    Optional[List[str]] = None,
    output_txt: Optional[Path]     = None,
    verbose:    bool               = False,
) -> List[SynonymGroup]:
    """
    Full pipeline:
      Load → Normalise → Merge → Export

    Returns the list of merged SynonymGroup objects.
    """
    logger = get_logger(__name__)
    profiler = Profiler()
    merger   = SynonymMerger()
    stats: dict = {
        "started_at": datetime.now().isoformat(),
        "sources": {},
    }

    enabled = sources or [s for s, c in SOURCES.items() if c["enabled"]]
    logger.info(f"منابع فعال: {enabled}")

    # ── Helper ────────────────────────────────────────────────────────────────
    def run(label: str, extractor_cls, *args, **kwargs) -> None:
        if label not in enabled:
            return
        with profiler.measure(label):
            try:
                ext    = extractor_cls(*args, **kwargs)
                groups = ext.extract()
                for g in groups:
                    merger.add_group(g)
                stats["sources"][label] = {"groups": len(groups), "status": "ok"}
                logger.info(f"[{label}] ✓ {len(groups):,} گروه")
            except Exception as exc:
                logger.warning(f"[{label}] رد شد — {exc}")
                stats["sources"][label] = {"status": "error", "error": str(exc)}

    # ── Run extractors ────────────────────────────────────────────────────────
    run("farsnet",    FarsNetExtractor)
    run("csv",        CSVExtractor)
    run("wikipedia",  WikipediaExtractor)
    run("technology", TechnologyExtractor)

    # farhangestan و dehkhoda از طريق CSV extractor پشتيباني مي‌شوند
    # (فايل‌هاي CSV/JSON آن‌ها را در data/csv/ قرار دهيد)

    # ── Merge ─────────────────────────────────────────────────────────────────
    logger.info("در حال ادغام گروه‌ها …")
    with profiler.measure("merge"):
        merged = merger.get_merged_groups()

    # ── Export ────────────────────────────────────────────────────────────────
    logger.info("در حال خروجي‌گيري …")
    with profiler.measure("export"):
        exporter = SynonymExporter(merged)
        out_path = output_txt or OUTPUT_TXT
        exporter.to_txt(out_path)
        exporter.to_json(OUTPUT_JSON)
        exporter.to_csv(OUTPUT_CSV)

    # ── Stats ─────────────────────────────────────────────────────────────────
    ex_stats = exporter.stats()
    stats.update({
        "finished_at":        datetime.now().isoformat(),
        "total_groups":       ex_stats["total_groups"],
        "total_unique_words": ex_stats["total_unique_words"],
        "avg_group_size":     round(ex_stats["avg_group_size"], 2),
        "source_contribution": ex_stats["source_contribution"],
        "timing":             profiler.get_summary(),
    })
    STATS_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATS_FILE.write_text(json.dumps(stats, ensure_ascii=False, indent=2))

    print("\n" + "═" * 55)
    print(f"  گروه‌هاي مترادف : {ex_stats['total_groups']:>8,}")
    print(f"  واژگان يکتا     : {ex_stats['total_unique_words']:>8,}")
    print(f"  ميانگين گروه    : {ex_stats['avg_group_size']:>8.1f} کلمه")
    print(f"  زمان کل         : {profiler.total():>8.2f} ثانيه")
    print("─" * 55)
    print(f"  خروجي اصلي  → {out_path}")
    print(f"  خروجي JSON  → {OUTPUT_JSON}")
    print("═" * 55 + "\n")

    return merged


# ── CLI ───────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        prog="builder",
        description="Persian Synonym Builder — جمع‌آوري مترادفات فارسي",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
مثال:
  python builder.py
  python builder.py --sources technology farsnet
  python builder.py --output ~/my_synonyms.txt --verbose
  python builder.py --list-sources
        """,
    )
    parser.add_argument(
        "--sources", "-s",
        nargs="+",
        choices=list(SOURCES.keys()),
        metavar="SOURCE",
        help="منابعي که بايد استفاده شوند (پيش‌فرض: همه)",
    )
    parser.add_argument(
        "--output", "-o",
        type=Path,
        help="مسير فايل خروجي (پيش‌فرض: output/synonyms.txt)",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="لاگ‌هاي کامل‌تر",
    )
    parser.add_argument(
        "--list-sources",
        action="store_true",
        help="نمايش منابع موجود و خروج",
    )

    args = parser.parse_args()
    setup_logging(verbose=args.verbose, log_dir=LOG_DIR)

    if args.list_sources:
        print("\nمنابع موجود:\n")
        for name, cfg in SOURCES.items():
            star   = "★" * cfg["priority"] + "☆" * (5 - cfg["priority"])
            status = "✓ فعال" if cfg["enabled"] else "✗ غيرفعال"
            print(f"  {name:<15} [{star}]  {cfg['label']:<35}  {status}")
        print()
        sys.exit(0)

    build_synonyms(
        sources    = args.sources,
        output_txt = args.output,
        verbose    = args.verbose,
    )


if __name__ == "__main__":
    main()
