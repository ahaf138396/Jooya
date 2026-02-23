"""Robots.txt management service."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlsplit

import httpx

from radar.config import get_settings
from radar.domain.models import RobotsCache
from radar.infra.repositories.robots_repo import RobotsRepository
from radar.utils.robots_parser import RobotsHelper

logger = logging.getLogger(__name__)


class RobotsService:
    def __init__(self, repo: RobotsRepository, client: httpx.Client | None = None) -> None:
        self.repo = repo
        self.client = client or httpx.Client(timeout=5)
        self.settings = get_settings()

    def refresh_robots_for_host(self, host: str) -> RobotsCache:
        url = f"https://{host}/robots.txt"
        content: Optional[str] = None
        is_valid = True
        parse_error: Optional[str] = None
        try:
            response = self.client.get(url)
            response.raise_for_status()
            content = response.text
        except Exception as exc:  # noqa: BLE001
            is_valid = False
            parse_error = str(exc)
            logger.error("Robots fetch failed", extra={"host": host, "error": str(exc)})

        helper = RobotsHelper(content) if content else RobotsHelper(None)
        crawl_delay = helper.crawl_delay(self.settings.joya_bot_user_agent)
        now = datetime.now(timezone.utc)
        cache = self.repo.get_by_host(host) or RobotsCache(host=host)
        cache.robots_txt = content
        cache.fetched_at = now
        cache.expires_at = now + timedelta(hours=24)
        cache.crawl_delay = crawl_delay
        cache.is_valid = is_valid
        cache.parse_error = parse_error
        updated = self.repo.upsert(cache)
        logger.info("Robots refreshed", extra={"host": host, "valid": is_valid})
        return updated

    def is_allowed(self, url: str) -> bool:
        host = urlsplit(url).hostname
        if not host:
            return False
        cache = self.repo.get_by_host(host)
        if cache is None or (cache.expires_at and cache.expires_at <= datetime.now(timezone.utc)):
            # Optimistically allow while refreshing.
            self.refresh_robots_for_host(host)
            return True
        helper = RobotsHelper(cache.robots_txt)
        allowed = helper.is_allowed(self.settings.joya_bot_user_agent, url)
        if not allowed:
            logger.info("URL disallowed by robots", extra={"host": host, "url": url})
        return allowed
