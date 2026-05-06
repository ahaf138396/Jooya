import gzip
import os
from datetime import datetime, timedelta
from typing import Optional

from bson.binary import Binary
from loguru import logger
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import ConfigurationError, OperationFailure


MONGO_TEXT_GZIP_THRESHOLD = int(os.getenv("MONGO_TEXT_GZIP_THRESHOLD", "200000"))
MONGO_TEXT_MAX_BYTES = int(os.getenv("MONGO_TEXT_MAX_BYTES", "2000000"))
MONGO_PAGE_RETENTION_DAYS = int(os.getenv("MONGO_PAGE_RETENTION_DAYS", "90"))
MONGO_PAGE_ARCHIVE_AFTER_DAYS = int(os.getenv("MONGO_PAGE_ARCHIVE_AFTER_DAYS", "30"))
MONGO_METADATA_RETENTION_DAYS = int(os.getenv("MONGO_METADATA_RETENTION_DAYS", "180"))
MONGO_METADATA_PURGE_INTERVAL_DAYS = int(os.getenv("MONGO_METADATA_PURGE_INTERVAL_DAYS", "7"))
MONGO_FINGERPRINT_RECENT_PAGES_CAP = int(os.getenv("MONGO_FINGERPRINT_RECENT_PAGES_CAP", "256"))



class MongoStorageManager:
    def __init__(
        self,
        uri: str,
        db_name: str | None = None,
        collection_name: str = "pages",
        max_html_bytes: Optional[int] = None,
    ):
        self.uri = uri
        self.db_name = db_name
        self.collection_name = collection_name
        self.max_html_bytes = max_html_bytes
        self.client: AsyncIOMotorClient | None = None
        self.collection = None
        self.metadata_collection = None

    async def connect(self) -> None:
        self.client = AsyncIOMotorClient(self.uri)

        if self.db_name:
            db = self.client[self.db_name]
        else:
            try:
                db = self.client.get_default_database()
            except ConfigurationError:
                db = self.client["jooya_crawler"]

        self.db_name = db.name
        self.collection = db[self.collection_name]
        self.metadata_collection = db["metadata"]

        indexes = await self.collection.index_information()

        if "url_1" not in indexes:
            await self.collection.create_index(
                [("url", 1)],
                name="url_1",
                unique=True,
                background=True,
            )

        await self._ensure_retention_indexes()
        logger.info(f"Connected to MongoDB: {self.uri} (db={self.db_name})")

    async def close(self) -> None:
        if self.client is not None:
            self.client.close()
            logger.info("MongoDB client connection closed")
        self.client = None
        self.collection = None
        self.metadata_collection = None

    async def _ensure_retention_indexes(self) -> None:
        if self.collection is None or self.metadata_collection is None:
            return

        await self.collection.create_index(
            [("fetched_at", 1)],
            expireAfterSeconds=max(MONGO_PAGE_RETENTION_DAYS, 1) * 24 * 3600,
            name="ttl_pages_fetched_at",
            background=True,
        )
        await self.collection.create_index(
            [("archived_at", 1)],
            name="idx_pages_archived_at",
            background=True,
        )
        await self.collection.create_index(
            [("status_code", 1), ("fetched_at", -1)],
            name="idx_pages_status_fetched_desc",
            background=True,
        )
        await self.collection.create_index(
            [("fetched_at", -1)],
            name="idx_pages_fetched_desc",
            background=True,
        )
        metadata_ttl_seconds = max(MONGO_METADATA_RETENTION_DAYS, 1) * 24 * 3600
        try:
            await self.metadata_collection.create_index(
                [("updated_at", 1)],
                expireAfterSeconds=metadata_ttl_seconds,
                name="ttl_metadata_updated_at",
                background=True,
                partialFilterExpression={"kind": {"$ne": "domain_block_fingerprint"}},
            )
        except OperationFailure as exc:
            if exc.code != 67:
                raise
            logger.warning(
                "Falling back to non-partial metadata TTL index because partial filter is not supported",
                error=str(exc),
            )
            await self.metadata_collection.create_index(
                [("updated_at", 1)],
                expireAfterSeconds=metadata_ttl_seconds,
                name="ttl_metadata_updated_at",
                background=True,
            )
        await self.metadata_collection.create_index(
            [("kind", 1), ("domain", 1)],
            name="uq_metadata_kind_domain",
            unique=True,
            background=True,
            partialFilterExpression={"kind": "domain_block_fingerprint"},
        )

    async def _compact_and_purge_domain_fingerprint(self, domain: str, now: datetime) -> None:
        if self.metadata_collection is None:
            return

        retention_cutoff = now - timedelta(days=max(MONGO_METADATA_RETENTION_DAYS, 1))
        compact_cutoff = now - timedelta(days=max(MONGO_METADATA_PURGE_INTERVAL_DAYS, 1))
        await self.metadata_collection.update_one(
            {"kind": "domain_block_fingerprint", "domain": domain},
            {
                "$pull": {"recent_pages": {"at": {"$lt": compact_cutoff}}},
                "$set": {"expires_at": retention_cutoff},
            },
        )

    async def update_domain_block_fingerprints(
        self,
        *,
        domain: str,
        page_url: str,
        fingerprint_counts: dict[str, int],
        recent_window: int,
        repeat_threshold: int,
        min_text_length: int,
    ) -> set[str]:
        """Update per-domain fingerprint counters and return frequent hashes."""
        if not domain or self.metadata_collection is None:
            return set()

        now = datetime.utcnow()
        fingerprints = sorted({fp for fp in fingerprint_counts if fp})

        await self.metadata_collection.update_one(
            {"kind": "domain_block_fingerprint", "domain": domain},
            {
                "$push": {
                    "recent_pages": {
                        "$each": [{"url": page_url, "fingerprints": fingerprints, "at": now}],
                        "$slice": -min(max(int(recent_window), 1), max(MONGO_FINGERPRINT_RECENT_PAGES_CAP, 1)),
                    }
                },
                "$set": {
                    "updated_at": now,
                    "repeat_threshold": int(repeat_threshold),
                    "min_text_length": int(min_text_length),
                    "window_size": int(recent_window),
                },
                "$setOnInsert": {
                    "kind": "domain_block_fingerprint",
                    "domain": domain,
                    "created_at": now,
                },
            },
            upsert=True,
        )

        doc = await self.metadata_collection.find_one(
            {"kind": "domain_block_fingerprint", "domain": domain},
            {"recent_pages": 1},
        )
        if not doc:
            return set()

        aggregate: dict[str, int] = {}
        for page in doc.get("recent_pages", []):
            for fp in page.get("fingerprints", []):
                aggregate[fp] = aggregate.get(fp, 0) + 1

        threshold = max(int(repeat_threshold), 2)
        return {fp for fp, count in aggregate.items() if count >= threshold}

    async def save_page(self, url: str, status_code: int, html: str) -> None:
        if self.collection is None:
            raise RuntimeError("MongoStorageManager is not connected")

        html_bytes = html.encode("utf-8", errors="ignore")

        absurd_limit = (self.max_html_bytes or 0) * 10 if self.max_html_bytes else 50_000_000
        if len(html_bytes) > absurd_limit:
            logger.warning(
                "Skipping persist for overly large HTML document",
                url=url,
                size=len(html_bytes),
            )
            return

        truncated_bytes = html_bytes
        if self.max_html_bytes is not None and len(truncated_bytes) > self.max_html_bytes:
            truncated_bytes = truncated_bytes[: self.max_html_bytes]

        truncated_html = truncated_bytes.decode("utf-8", errors="ignore")

        doc: dict[str, object] = {
            "url": url,
            "status_code": status_code,
            "length": len(truncated_bytes),
            "fetched_at": datetime.utcnow(),
        }

        if len(truncated_bytes) > 200_000:
            compressed_bytes = gzip.compress(truncated_bytes)
            doc.update(
                {
                    "html": None,
                    "html_compressed": Binary(compressed_bytes),
                    "compression": "gzip",
                    "compressed_length": len(compressed_bytes),
                }
            )
        else:
            doc["html"] = truncated_html

        await self.collection.update_one(
            {"url": url},
            {
                "$set": doc,
                "$setOnInsert": {
                    "created_at": datetime.utcnow()
                }
            },
            upsert=True,
        )

    async def save_parsed_text(
            self,
            url: str,
            text: str,
            quality_metrics: Optional[dict] = None,  # اضافه شد برای دریافت خروجی worker
            *,
            gzip_threshold: Optional[int] = None,
            max_bytes: Optional[int] = None,
            metadata: Optional[dict[str, object]] = None,
    ) -> None:
        """Persist parsed text with optional gzip compression."""

        # اگر نه متن داریم، نه متریک و نه متادیتا، کاری نکن
        if not text and not quality_metrics and not metadata:
            return

        if self.collection is None:
            raise RuntimeError("MongoStorageManager is not connected")

        threshold = gzip_threshold if gzip_threshold is not None else MONGO_TEXT_GZIP_THRESHOLD
        max_allowed = max_bytes if max_bytes is not None else MONGO_TEXT_MAX_BYTES

        text_bytes = text.encode("utf-8", errors="ignore") if text else b""
        if len(text_bytes) > max_allowed:
            text_bytes = text_bytes[:max_allowed]
            text = text_bytes.decode("utf-8", errors="ignore")

        doc: dict[str, object] = {
            "text_length": len(text_bytes),
            "parsed_at": datetime.now(),
        }

        # ذخیره متریک‌های کیفیت در یک فیلد جداگانه
        if quality_metrics:
            doc["quality"] = quality_metrics

        # اگر متادیتای دیگری هم بود (برای سازگاری با کدهای دیگر)
        if metadata:
            doc.update(metadata)

        if text_bytes and len(text_bytes) > threshold:
            compressed = gzip.compress(text_bytes)
            doc.update(
                {
                    "text": None,
                    "text_compressed": Binary(compressed),
                    "text_compression": "gzip",
                    "text_compressed_length": len(compressed),
                }
            )
        elif text_bytes:
            doc["text"] = text

        await self.collection.update_one({"url": url}, {"$set": doc}, upsert=True)

    async def get_page_doc(self, url: str) -> Optional[dict]:
        if self.collection is None:
            raise RuntimeError("MongoStorageManager is not connected")
        return await self.collection.find_one({"url": url})

    async def get_html(self, url: str) -> Optional[str]:
        doc = await self.get_page_doc(url)
        if not doc:
            return None

        html = doc.get("html")
        if isinstance(html, str) and html:
            return html

        blob = doc.get("html_compressed")
        if blob:
            raw = bytes(blob)  # bson Binary -> bytes
            if doc.get("compression") == "gzip":
                try:
                    return gzip.decompress(raw).decode("utf-8", errors="ignore")
                except Exception:
                    return None

        return None
