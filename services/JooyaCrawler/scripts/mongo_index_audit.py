from __future__ import annotations

import argparse
import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient


@dataclass(frozen=True)
class IndexDropPlan:
    name: str
    reason: str


def _normalized_key(spec: dict[str, Any]) -> tuple[tuple[str, int], ...]:
    return tuple((field, int(direction)) for field, direction in spec.get("key", []))


def choose_duplicate_drops(indexes: dict[str, dict[str, Any]]) -> list[IndexDropPlan]:
    seen: dict[tuple[tuple[str, int], ...], str] = {}
    drops: list[IndexDropPlan] = []

    for name, spec in indexes.items():
        if name == "_id_":
            continue
        key = _normalized_key(spec)
        if not key:
            continue
        if key in seen:
            drops.append(IndexDropPlan(name=name, reason=f"duplicate_of={seen[key]}"))
        else:
            seen[key] = name
    return drops


def choose_quality_index_drops(indexes: dict[str, dict[str, Any]]) -> list[IndexDropPlan]:
    asc = None
    desc = None
    for name, spec in indexes.items():
        key = _normalized_key(spec)
        if key == (("quality.quality_confidence", 1),):
            asc = name
        elif key == (("quality.quality_confidence", -1),):
            desc = name

    if asc and desc:
        return [IndexDropPlan(name=asc, reason=f"prefer_descending={desc}")]
    return []


def find_canonical_url_index(indexes: dict[str, dict[str, Any]], with_history: bool) -> str | None:
    if with_history:
        preferred = (("url", 1), ("fetched_at", -1))
        for name, spec in indexes.items():
            if _normalized_key(spec) == preferred and bool(spec.get("unique")):
                return name
        return None

    for name, spec in indexes.items():
        if _normalized_key(spec) == (("url", 1),) and bool(spec.get("unique")):
            return name
    return None


def desired_page_indexes() -> dict[str, dict[str, Any]]:
    return {
        "url_1": {
            "key": [("url", 1)],
            "unique": True,
        },
        "ttl_pages_fetched_at": {
            "key": [("fetched_at", 1)],
            "expireAfterSeconds": max(int(os.getenv("MONGO_PAGE_RETENTION_DAYS", "90")), 1) * 24 * 3600,
        },
        "idx_pages_archived_at": {
            "key": [("archived_at", 1)],
        },
        "idx_pages_status_fetched_desc": {
            "key": [("status_code", 1), ("fetched_at", -1)],
        },
        "idx_pages_fetched_desc": {
            "key": [("fetched_at", -1)],
        },
    }


def diff_indexes(
    desired: dict[str, dict[str, Any]],
    actual: dict[str, dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    missing = []
    mismatched = []

    for name, d_spec in desired.items():
        a_spec = actual.get(name)
        if a_spec is None:
            missing.append({"name": name, "desired": d_spec})
            continue
        if _normalized_key(d_spec) != _normalized_key(a_spec):
            mismatched.append({"name": name, "desired": d_spec, "actual": a_spec})
            continue
        if "unique" in d_spec and bool(a_spec.get("unique")) != bool(d_spec.get("unique")):
            mismatched.append({"name": name, "desired": d_spec, "actual": a_spec})

    unexpected = [
        {"name": name, "actual": spec}
        for name, spec in actual.items()
        if name != "_id_" and name not in desired
    ]

    return {"missing": missing, "mismatched": mismatched, "unexpected": unexpected}


async def run_audit(uri: str, db_name: str, collection_name: str) -> dict[str, Any]:
    client = AsyncIOMotorClient(uri)
    try:
        coll = client[db_name][collection_name]
        actual = await coll.index_information()
        desired = desired_page_indexes()

        return {
            "collection": f"{db_name}.{collection_name}",
            "diff": diff_indexes(desired, actual),
            "drop_candidates": {
                "duplicates": [drop.__dict__ for drop in choose_duplicate_drops(actual)],
                "quality": [drop.__dict__ for drop in choose_quality_index_drops(actual)],
            },
            "rollback": {
                "safe_drop_order": [
                    "idx_pages_status_fetched_desc",
                    "idx_pages_fetched_desc",
                ],
                "note": "drop only if they exist; keep url_1 and ttl_pages_fetched_at",
            },
        }
    finally:
        client.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit MongoDB page indexes")
    parser.add_argument("--uri", default=os.getenv("MONGO_URI", "mongodb://localhost:27017/jooya_crawler"))
    parser.add_argument("--db", default=os.getenv("MONGO_DB_NAME", "jooya_crawler"))
    parser.add_argument("--collection", default=os.getenv("MONGO_COLLECTION", "pages"))
    args = parser.parse_args()

    result = asyncio.run(run_audit(args.uri, args.db, args.collection))
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
