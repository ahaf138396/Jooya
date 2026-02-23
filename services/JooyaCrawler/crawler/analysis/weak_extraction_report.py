import argparse
import asyncio
from collections import defaultdict
from urllib.parse import urlparse

from motor.motor_asyncio import AsyncIOMotorClient


def _domain(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _recommendation(stats: dict[str, float]) -> str:
    if stats["avg_text_html_ratio"] < 0.08 or stats["high_drop_share"] >= 0.35:
        return "domain_profile_tuning"
    if stats["ml_fallback_share"] >= 0.2 or stats["avg_quality_confidence"] < 0.4:
        return "model_retraining"
    return "monitor"


async def build_report(uri: str, db_name: str, min_pages: int, limit: int) -> dict:
    client = AsyncIOMotorClient(uri)
    db = client[db_name]
    collection = db["pages"]

    projection = {
        "url": 1,
        "quality.text_html_ratio": 1,
        "quality.sentence_drop_rate": 1,
        "quality.ml_fallback_rate": 1,
        "quality.quality_confidence": 1,
        "quality.extraction_method": 1,
    }

    cursor = collection.find({"quality": {"$exists": True}}, projection)

    agg: dict[str, dict] = defaultdict(
        lambda: {
            "pages": 0,
            "sum_text_html_ratio": 0.0,
            "sum_sentence_drop_rate": 0.0,
            "sum_ml_fallback_rate": 0.0,
            "sum_quality_confidence": 0.0,
            "low_ratio_pages": 0,
            "high_drop_pages": 0,
            "fallback_pages": 0,
            "methods": defaultdict(int),
        }
    )

    async for doc in cursor:
        domain = _domain(doc.get("url") or "")
        if not domain:
            continue
        quality = doc.get("quality") or {}
        ratio = float(quality.get("text_html_ratio", 0.0) or 0.0)
        drop_rate = float(quality.get("sentence_drop_rate", 0.0) or 0.0)
        fallback = float(quality.get("ml_fallback_rate", 0.0) or 0.0)
        confidence = float(quality.get("quality_confidence", 0.0) or 0.0)
        method = str(quality.get("extraction_method", "unknown"))

        row = agg[domain]
        row["pages"] += 1
        row["sum_text_html_ratio"] += ratio
        row["sum_sentence_drop_rate"] += drop_rate
        row["sum_ml_fallback_rate"] += fallback
        row["sum_quality_confidence"] += confidence
        row["low_ratio_pages"] += int(ratio < 0.08)
        row["high_drop_pages"] += int(drop_rate > 0.45)
        row["fallback_pages"] += int(fallback > 0.0)
        row["methods"][method] += 1

    report_rows = []
    for domain, row in agg.items():
        pages = row["pages"]
        if pages < min_pages:
            continue
        stats = {
            "domain": domain,
            "pages": pages,
            "avg_text_html_ratio": row["sum_text_html_ratio"] / pages,
            "avg_sentence_drop_rate": row["sum_sentence_drop_rate"] / pages,
            "avg_quality_confidence": row["sum_quality_confidence"] / pages,
            "ml_fallback_share": row["fallback_pages"] / pages,
            "high_drop_share": row["high_drop_pages"] / pages,
            "top_extraction_methods": sorted(
                row["methods"].items(),
                key=lambda item: item[1],
                reverse=True,
            )[:3],
        }
        stats["weak_extraction_score"] = round(
            (1.0 - min(stats["avg_text_html_ratio"] / 0.2, 1.0)) * 0.4
            + min(stats["avg_sentence_drop_rate"], 1.0) * 0.2
            + min(stats["ml_fallback_share"], 1.0) * 0.25
            + (1.0 - min(stats["avg_quality_confidence"], 1.0)) * 0.15,
            4,
        )
        stats["recommendation"] = _recommendation(stats)
        report_rows.append(stats)

    client.close()

    report_rows.sort(key=lambda item: item["weak_extraction_score"], reverse=True)
    return {
        "domains": report_rows[:limit],
        "generated_count": len(report_rows),
    }


async def _main() -> None:
    parser = argparse.ArgumentParser(description="Find domains with weak extraction quality.")
    parser.add_argument("--mongo-uri", default="mongodb://localhost:27017")
    parser.add_argument("--mongo-db", default="jooya_crawler")
    parser.add_argument("--min-pages", type=int, default=20)
    parser.add_argument("--limit", type=int, default=100)
    args = parser.parse_args()

    report = await build_report(args.mongo_uri, args.mongo_db, args.min_pages, args.limit)
    for row in report["domains"]:
        print(
            f"{row['domain']}\tpages={row['pages']}\tscore={row['weak_extraction_score']:.3f}"
            f"\tratio={row['avg_text_html_ratio']:.3f}\tdrop={row['avg_sentence_drop_rate']:.3f}"
            f"\tfallback={row['ml_fallback_share']:.3f}\tconfidence={row['avg_quality_confidence']:.3f}"
            f"\trecommendation={row['recommendation']}\tmethods={row['top_extraction_methods']}"
        )


if __name__ == "__main__":
    asyncio.run(_main())
