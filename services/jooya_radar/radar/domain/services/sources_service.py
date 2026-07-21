"""Business logic for managing sources."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from urllib.parse import urlsplit

import logging

from radar.domain.models import Source, SourceKind
from radar.infra.repositories.sources_repo import SourcesRepository

logger = logging.getLogger(__name__)


DEFAULT_CRAWL_POLICY = {
    "max_depth": 3,
    "default_recrawl_seconds": 43200,
    "respect_robots": True,
}

CATEGORY_DEFAULTS = {
    "news": 900,
    "blog": 86400,
}


class SourcesService:
    def __init__(self, repo: SourcesRepository) -> None:
        self.repo = repo

    def create_source(
        self,
        *,
        name: str,
        kind: SourceKind,
        seed_url: str,
        sitemap_url: Optional[str] = None,
        language: Optional[str] = None,
        category: Optional[str] = None,
        priority: int = 0,
        crawl_policy: Optional[Dict[str, Any]] = None,
    ) -> Source:
        seed_url = str(seed_url)
        sitemap_url = str(sitemap_url) if sitemap_url is not None else None

        self._validate_url(seed_url)
        existing = self.repo.get_by_seed_and_kind(seed_url, kind)
        if existing:
            raise ValueError("Source with this seed and kind already exists")

        policy = DEFAULT_CRAWL_POLICY.copy()
        policy.update(crawl_policy or {})
        if category and category in CATEGORY_DEFAULTS:
            policy.setdefault("default_recrawl_seconds", CATEGORY_DEFAULTS[category])

        source = Source(
            name=name,
            kind=kind,
            seed_url=seed_url,
            sitemap_url=sitemap_url,
            language=language,
            category=category,
            priority=priority,
            crawl_policy=policy,
            created_at=datetime.now(timezone.utc),
        )
        created = self.repo.create(source)
        logger.info("Source created", extra={"source_id": created.id, "seed_url": seed_url})
        return created

    def update_source(self, source_id: int, **updates: Any) -> Source:
        source = self.repo.get(source_id)
        if not source:
            raise ValueError("Source not found")
        if "seed_url" in updates:
            self._validate_url(updates["seed_url"])
        updated = self.repo.update(source, **updates)
        logger.info("Source updated", extra={"source_id": source_id})
        return updated

    def enable(self, source_id: int) -> Source:
        return self.update_source(source_id, is_active=True)

    def disable(self, source_id: int) -> Source:
        return self.update_source(source_id, is_active=False)

    def list_sources(self, *, is_active: Optional[bool] = None, kind: Optional[SourceKind] = None):
        return self.repo.list(is_active=is_active, kind=kind)

    def list_sources_paginated(
        self, *, is_active: Optional[bool] = None, kind: Optional[SourceKind] = None, page: int = 1, page_size: int = 20
    ) -> dict[str, object]:
        if page < 1:
            raise ValueError("page must be >= 1")
        if page_size < 1:
            raise ValueError("page_size must be >= 1")

        items, total_count = self.repo.list_paginated(is_active=is_active, kind=kind, page=page, page_size=page_size)
        total_pages = (total_count + page_size - 1) // page_size if total_count else 0
        return {
            "items": items,
            "total_count": total_count,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
        }

    def get(self, source_id: int) -> Optional[Source]:
        return self.repo.get(source_id)

    def _validate_url(self, url: str) -> None:
        parts = urlsplit(str(url))

        if not parts.scheme or not parts.netloc:
            raise ValueError("seed_url must include scheme and host")