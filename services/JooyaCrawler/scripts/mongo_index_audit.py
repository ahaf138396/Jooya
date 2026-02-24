from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pymongo import MongoClient
from pymongo.collection import Collection


@dataclass(frozen=True)
class IndexSignature:
    key: tuple[tuple[str, int], ...]
    unique: bool
    sparse: bool
    partial: str | None
    expire_after_seconds: int | None


@dataclass
class PlannedDrop:
    name: str
    reason: str


CANONICAL_URL_NO_HISTORY = (("url", 1),)
CANONICAL_URL_WITH_HISTORY = (("url", 1), ("fetched_at", -1))
STATUS_CREATED_SIGNATURE = (("status_code", 1), ("created_at", -1))
FETCHED_AT_200_PARTIAL = (("fetched_at", -1),)
QUALITY_CONF_ASC = (("quality.quality_confidence", 1),)
QUALITY_CONF_DESC = (("quality.quality_confidence", -1),)


def _normalize_key(key: Any) -> tuple[tuple[str, int], ...]:
    if isinstance(key, dict):
        return tuple((field, int(direction)) for field, direction in key.items())
    return tuple((field, int(direction)) for field, direction in key)


def _normalize_partial(partial: dict[str, Any] | None) -> str | None:
    if not partial:
        return None
    return json.dumps(partial, sort_keys=True, ensure_ascii=False)


def index_signature(index_info: dict[str, Any]) -> IndexSignature:
    return IndexSignature(
        key=_normalize_key(index_info["key"]),
        unique=bool(index_info.get("unique", False)),
        sparse=bool(index_info.get("sparse", False)),
        partial=_normalize_partial(index_info.get("partialFilterExpression")),
        expire_after_seconds=index_info.get("expireAfterSeconds"),
    )


def choose_duplicate_drops(indexes: dict[str, dict[str, Any]]) -> list[PlannedDrop]:
    grouped: dict[IndexSignature, list[str]] = {}
    for name, info in indexes.items():
        if name == "_id_":
            continue
        grouped.setdefault(index_signature(info), []).append(name)

    drops: list[PlannedDrop] = []
    for signature, names in grouped.items():
        if len(names) <= 1:
            continue
        keep = sorted(names)[0]
        for name in sorted(names):
            if name == keep:
                continue
            reason = f"exact-duplicate of {keep} ({signature.key})"
            drops.append(PlannedDrop(name=name, reason=reason))

    return drops


def choose_quality_index_drops(indexes: dict[str, dict[str, Any]]) -> list[PlannedDrop]:
    asc_names: list[str] = []
    desc_names: list[str] = []

    for name, info in indexes.items():
        key = _normalize_key(info["key"])
        if key == QUALITY_CONF_ASC:
            asc_names.append(name)
        elif key == QUALITY_CONF_DESC:
            desc_names.append(name)

    drops: list[PlannedDrop] = []
    if asc_names and desc_names:
        keep = sorted(desc_names)[0]
        for name in sorted(asc_names):
            drops.append(
                PlannedDrop(
                    name=name,
                    reason=(
                        "quality-confidence asc/desc overlap; keeping descending index "
                        f"{keep}"
                    ),
                )
            )
    return drops


def find_canonical_url_index(indexes: dict[str, dict[str, Any]], *, with_history: bool) -> str | None:
    target_key = CANONICAL_URL_WITH_HISTORY if with_history else CANONICAL_URL_NO_HISTORY
    for name, info in indexes.items():
        sig = index_signature(info)
        if sig.key == target_key and sig.unique:
            return name
    return None


def build_canonical_url_index(collection: Collection, *, with_history: bool, dry_run: bool) -> str:
    target_key = CANONICAL_URL_WITH_HISTORY if with_history else CANONICAL_URL_NO_HISTORY
    target_name = "url_1_fetched_at_-1_unique" if with_history else "url_1"
    if dry_run:
        return target_name
    return collection.create_index(list(target_key), unique=True, name=target_name, background=True)


def gather_index_size_snapshot(collection: Collection) -> dict[str, Any]:
    stats = collection.database.command("collStats", collection.name)
    index_sizes = stats.get("indexSizes", {})
    total_index_size = sum(int(v) for v in index_sizes.values())
    return {
        "totalIndexSize": total_index_size,
        "indexSizes": index_sizes,
        "count": stats.get("count"),
        "size": stats.get("size"),
        "storageSize": stats.get("storageSize"),
    }


def gather_query_inventory(db, collection_name: str, limit: int = 50) -> dict[str, Any]:
    inventory: dict[str, Any] = {
        "profiler_enabled": False,
        "samples": [],
    }

    profile_level = db.command("profile", -1)
    inventory["profiler_level"] = profile_level.get("was")
    inventory["profiler_enabled"] = profile_level.get("was", 0) > 0

    if not inventory["profiler_enabled"]:
        inventory["note"] = "Profiler is disabled. Enable profiling to collect real query patterns."
        return inventory

    ns = f"{db.name}.{collection_name}"
    cursor = db["system.profile"].find({"ns": ns}).sort("ts", -1).limit(limit)

    for doc in cursor:
        command = doc.get("command", {})
        sample = {
            "ts": doc.get("ts").isoformat() if doc.get("ts") else None,
            "op": doc.get("op"),
            "millis": doc.get("millis"),
            "planSummary": doc.get("planSummary"),
            "filter": command.get("filter") or command.get("q"),
            "sort": command.get("sort"),
            "hint": command.get("hint"),
        }
        inventory["samples"].append(sample)

    return inventory


def apply_drop_plan(collection: Collection, drops: list[PlannedDrop], *, dry_run: bool) -> list[dict[str, str]]:
    applied: list[dict[str, str]] = []
    for drop in drops:
        if not dry_run:
            collection.drop_index(drop.name)
        applied.append({"name": drop.name, "reason": drop.reason})
    return applied


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit and optimize MongoDB indexes for crawler pages.")
    parser.add_argument("--mongo-uri", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--collection", default="pages")
    parser.add_argument("--url-history", action="store_true", help="Use canonical unique index on (url, fetched_at).")
    parser.add_argument("--apply", action="store_true", help="Apply index drops/creates. Default is dry-run.")
    parser.add_argument("--report", default="mongo_index_audit_report.json")
    args = parser.parse_args()

    dry_run = not args.apply
    client = MongoClient(args.mongo_uri)
    db = client[args.db]
    collection = db[args.collection]

    indexes = collection.index_information()
    duplicate_drops = choose_duplicate_drops(indexes)
    quality_drops = choose_quality_index_drops(indexes)

    drop_candidates = {drop.name: drop for drop in duplicate_drops}
    for drop in quality_drops:
        drop_candidates.setdefault(drop.name, drop)

    canonical_exists = find_canonical_url_index(indexes, with_history=args.url_history) is not None

    before_stats = gather_index_size_snapshot(collection)
    dropped = apply_drop_plan(collection, list(drop_candidates.values()), dry_run=dry_run)

    created_index = None
    if not canonical_exists:
        created_index = build_canonical_url_index(collection, with_history=args.url_history, dry_run=dry_run)

    after_stats = gather_index_size_snapshot(collection)
    query_inventory = gather_query_inventory(db, args.collection)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dry_run": dry_run,
        "db": args.db,
        "collection": args.collection,
        "canonical_mode": "url+fetched_at" if args.url_history else "url-only",
        "dropped_indexes": dropped,
        "created_canonical_index": created_index,
        "before": before_stats,
        "after": after_stats,
        "write_latency_comparison_note": (
            "Run workload-level benchmark (e.g., batch update_one/save_page) before/after with your production traffic shape."
        ),
        "query_inventory": query_inventory,
    }

    report_path = Path(args.report)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
