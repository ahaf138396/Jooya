"""Service for discovering URLs from sources."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Iterable, List
from urllib.parse import urljoin
import xml.etree.ElementTree as ET

import httpx

from radar.domain.models import Source, SourceKind
from radar.utils.urls import get_host, normalize_url

logger = logging.getLogger(__name__)


class DiscoveryService:
    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._owns_http_client = http_client is None
        self.http_client = http_client or httpx.Client(timeout=10)

    def close(self) -> None:
        if self._owns_http_client:
            self.http_client.close()

    def _fetch(self, url: str) -> httpx.Response | None:
        try:
            response = self.http_client.get(url, follow_redirects=True)
            response.raise_for_status()
            return response
        except Exception as exc:  # noqa: BLE001
            logger.error("Discovery fetch failed", extra={"url": url, "error": str(exc)})
        return None

    def generate_seed_urls(self, source: Source) -> list[str]:
        seeds = [normalize_url(source.seed_url)]
        if source.kind == SourceKind.WEBSITE:
            for path in ("/news", "/blog", "/category"):
                seeds.append(normalize_url(urljoin(source.seed_url, path)))
        if source.kind != SourceKind.API:
            seeds.extend(self.autodetect_rss(source))
        seeds = list({url for url in seeds})
        logger.info("Generated seeds", extra={"source_id": source.id, "count": len(seeds)})
        return seeds

    def discover_from_sitemap(self, source: Source) -> list[str]:
        sitemap_url = source.sitemap_url or urljoin(source.seed_url, "/sitemap.xml")
        try:
            response = self.http_client.get(sitemap_url)
            response.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            logger.error("Failed to fetch sitemap", extra={"source_id": source.id, "error": str(exc)})
            return []

        urls: List[str] = []
        try:
            tree = ET.fromstring(response.text)
            for loc in tree.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc"):
                urls.append(loc.text or "")
        except ET.ParseError as exc:
            logger.error("Failed to parse sitemap", extra={"source_id": source.id, "error": str(exc)})
            return []

        normalized = self.normalize_and_filter_urls(urls, source)
        logger.info("Sitemap discovery completed", extra={"source_id": source.id, "count": len(normalized)})
        return normalized

    def autodetect_rss(self, source: Source) -> list[str]:
        response = self._fetch(source.seed_url)
        candidates: list[str] = []
        if response is not None:
            parser = _HtmlLinkParser()
            parser.feed(response.text)
            candidates.extend(parser.rss_links)
        for path in ("/feed", "/rss", "/rss.xml", "/atom.xml"):
            candidates.append(urljoin(source.seed_url, path))
        normalized = self.normalize_and_filter_urls(candidates, source)
        logger.info("RSS autodetection", extra={"source_id": source.id, "count": len(normalized)})
        return normalized

    def discover_from_html(self, source: Source) -> list[str]:
        response = self._fetch(source.seed_url)
        if response is None or not response.text:
            return []
        parser = _HtmlLinkParser()
        parser.feed(response.text)
        normalized = self.normalize_and_filter_urls(parser.links, source)
        logger.info("HTML discovery completed", extra={"source_id": source.id, "count": len(normalized)})
        return normalized

    def normalize_and_filter_urls(self, urls: Iterable[str], source: Source) -> list[str]:
        host = get_host(source.seed_url)
        normalized: list[str] = []
        for url in urls:
            norm = normalize_url(url, base=source.seed_url)
            if get_host(norm) != host:
                continue
            normalized.append(norm)
        return list(dict.fromkeys(normalized))


class _HtmlLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.rss_links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): v for k, v in attrs if v}
        if tag.lower() == "a" and "href" in attr_map:
            self.links.append(attr_map["href"])
        if tag.lower() == "link" and attr_map.get("href"):
            rel = (attr_map.get("rel") or "").lower()
            type_hint = (attr_map.get("type") or "").lower()
            if "alternate" in rel and any(token in type_hint for token in ("rss", "atom")):
                self.rss_links.append(attr_map["href"])
