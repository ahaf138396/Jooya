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

    def _fetch_robots(self, host: str, scheme: str) -> str:
        url = f"{scheme}://{host}/robots.txt"
        response = self.client.get(url)
        response.raise_for_status()
        return response.text

    def refresh_robots_for_host(self, host: str, preferred_scheme: str = "https") -> RobotsCache:
        scheme = preferred_scheme if preferred_scheme in {"http", "https"} else "https"
        fallback_scheme = "http" if scheme == "https" else "https"
        content: Optional[str] = None
        is_valid = True
        parse_error: Optional[str] = None

        try:
            content = self._fetch_robots(host, scheme)
        except Exception as primary_exc:  # noqa: BLE001
            logger.warning(
                "Primary robots fetch failed; attempting fallback scheme",
                extra={"host": host, "scheme": scheme, "error": str(primary_exc)},
            )
            try:
                response = self.client.get(f"{fallback_scheme}://{host}/robots.txt", timeout=2)
                response.raise_for_status()
                content = response.text
            except Exception as fallback_exc:  # noqa: BLE001
                exc = fallback_exc
                is_valid = False
                parse_error = str(exc)
                logger.error(
                    "Robots fetch failed",
                    extra={
                        "host": host,
                        "preferred_scheme": scheme,
                        "fallback_scheme": fallback_scheme,
                        "primary_error": str(primary_exc),
                        "error": str(exc),
                    },
                )

        if content is None:
            is_valid = False
            parse_error = parse_error or "Failed to fetch robots.txt"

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
        parsed_url = urlsplit(url)
        host = parsed_url.hostname
        if not host:
            return False

        scheme = parsed_url.scheme or "https"
        policy = self.settings.robots_fetch_failure_policy.lower()
        is_strict_policy = policy == "strict"

        cache = self.repo.get_by_host(host)
        if cache is None or (cache.expires_at and cache.expires_at <= datetime.now(timezone.utc)):
            refreshed = self.refresh_robots_for_host(host, preferred_scheme=scheme)
            if not refreshed.is_valid:
                return not is_strict_policy
            cache = refreshed

        helper = RobotsHelper(cache.robots_txt)
        allowed = helper.is_allowed(self.settings.joya_bot_user_agent, url)
        if not allowed:
            logger.info("URL disallowed by robots", extra={"host": host, "url": url})
        return allowed
