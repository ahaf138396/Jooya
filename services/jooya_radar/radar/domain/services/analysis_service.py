"""Run-scoped website crawl used by the exhibition Analysis Run API."""
from __future__ import annotations

import ipaddress
import json
import socket
import uuid
from collections import deque
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx
from sqlalchemy import select, update
from sqlalchemy.orm import Session, sessionmaker

from radar.domain.models import AnalysisPage, AnalysisRun
from radar.infra.db import SessionLocal

MAX_PAGES_PER_RUN = 10
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_DISCOVERED_URLS = 500
REQUEST_TIMEOUT_SECONDS = 12
USER_AGENT = "JooyaExhibitionBot/1.0 (+https://jooya.ir)"
DEMO_RUN_PATH = Path(__file__).resolve().parents[2] / "demo" / "demo_run.json"


class UnsafeURL(ValueError):
    """The submitted or discovered URL is outside the permitted network scope."""


def normalize_url(value: str) -> str:
    """Normalize an HTTP(S) URL and reject ambiguous or credentialed URLs."""
    try:
        parts = urlsplit(value.strip())
        scheme = parts.scheme.lower()
        if scheme not in {"http", "https"} or not parts.hostname or parts.username or parts.password:
            raise UnsafeURL("Only credential-free HTTP and HTTPS URLs are allowed.")
        host = parts.hostname.encode("idna").decode("ascii").lower().rstrip(".")
        port = parts.port
        if not host or (port is not None and not 1 <= port <= 65535):
            raise UnsafeURL("The URL host or port is invalid.")
        netloc = f"[{host}]" if ":" in host else host
        if port and port != (443 if scheme == "https" else 80):
            netloc = f"{netloc}:{port}"
        path = parts.path or "/"
        return urlunsplit((scheme, netloc, path, parts.query, ""))
    except (UnicodeError, ValueError) as exc:
        if isinstance(exc, UnsafeURL):
            raise
        raise UnsafeURL("The URL is malformed.") from exc


def site_scope(url: str) -> tuple[str, int | None]:
    parts = urlsplit(url)
    return (parts.hostname or "", parts.port)


def _is_in_scope(url: str, expected_scope: tuple[str, int | None]) -> bool:
    parts = urlsplit(url)
    host, explicit_port = expected_scope
    if parts.hostname != host:
        return False
    if explicit_port is None:
        return parts.port is None
    actual_port = parts.port or (443 if parts.scheme == "https" else 80)
    return actual_port == explicit_port


def validate_public_destination(url: str, resolver=socket.getaddrinfo) -> None:
    """Reject non-global DNS answers before every outbound request.

    The HTTP client resolves the host again when it opens a socket, so this
    check narrows but cannot eliminate a DNS-rebinding race without a pinned
    resolver/transport at the network layer.
    """
    normalized = normalize_url(url)
    host = urlsplit(normalized).hostname
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        try:
            answers = resolver(host, None, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise UnsafeURL("The website host could not be resolved.") from exc
        addresses = []
        for answer in answers:
            try:
                addresses.append(ipaddress.ip_address(answer[4][0].split("%", 1)[0]))
            except ValueError as exc:
                raise UnsafeURL("The website resolved to an invalid address.") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise UnsafeURL("Private, local, reserved, and non-public destinations are not allowed.")


class _PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title: list[str] = []
        self.description: str | None = None
        self.html_lang: str | None = None
        self.canonical_url: str | None = None
        self.meta_robots: str | None = None
        self.h1_count = 0
        self.headings: list[str] = []
        self.links: list[str] = []
        self.text_chunks: list[str] = []
        self._in_title = False
        self._heading_level = 0
        self._heading_text: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag.lower() == "html":
            self.html_lang = attributes.get("lang")
        if tag.lower() in {"script", "style", "noscript"}:
            self._hidden_depth += 1
        if tag.lower() == "title":
            self._in_title = True
        if tag.lower() in {"h1", "h2", "h3"}:
            self._heading_level += 1
            self._heading_text = []
            if tag.lower() == "h1":
                self.h1_count += 1
        if tag.lower() == "meta":
            name = (attributes.get("name") or "").lower()
            if name == "description":
                self.description = attributes.get("content")
            elif name == "robots":
                self.meta_robots = attributes.get("content")
        if tag.lower() == "link" and "canonical" in (attributes.get("rel") or "").lower().split():
            self.canonical_url = attributes.get("href")
        if tag.lower() == "a" and attributes.get("href"):
            self.links.append(attributes["href"] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False
        if tag.lower() in {"script", "style", "noscript"} and self._hidden_depth:
            self._hidden_depth -= 1
        if tag.lower() in {"h1", "h2", "h3"} and self._heading_level:
            heading = " ".join("".join(self._heading_text).split())
            if heading:
                self.headings.append(heading)
            self._heading_level -= 1

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title.append(data)
        if not self._hidden_depth:
            self.text_chunks.append(data)
        if self._heading_level:
            self._heading_text.append(data)


def fetch_page(url: str, expected_scope: tuple[str, int | None]) -> dict:
    """Fetch one HTML page with checked redirects, timeouts, and a byte cap."""
    current = normalize_url(url)
    with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, follow_redirects=False, trust_env=False) as client:
        for _ in range(6):
            if not _is_in_scope(current, expected_scope):
                raise UnsafeURL("A redirect left the analysis website scope.")
            validate_public_destination(current)
            with client.stream("GET", current, headers={"User-Agent": USER_AGENT}) as response:
                if response.is_redirect:
                    location = response.headers.get("location")
                    if not location:
                        raise ValueError(f"HTTP {response.status_code} redirect did not include a destination.")
                    current = normalize_url(urljoin(current, location))
                    continue
                if response.status_code >= 400:
                    raise ValueError(f"HTTP {response.status_code}")
                content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type not in {"text/html", "application/xhtml+xml"}:
                    raise ValueError("The response is not an HTML page.")
                length = response.headers.get("content-length")
                if length and int(length) > MAX_RESPONSE_BYTES:
                    raise ValueError("The page exceeded the 2 MiB response limit.")
                chunks: list[bytes] = []
                size = 0
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > MAX_RESPONSE_BYTES:
                        raise ValueError("The page exceeded the 2 MiB response limit.")
                    chunks.append(chunk)
                html = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")
                parser = _PageParser()
                parser.feed(html)
                page_text = " ".join(parser.text_chunks)
                visible_words = page_text.split()
                alphabetic_char_count = sum(character.isalpha() for character in page_text)
                persian_script_char_count = sum(
                    character.isalpha()
                    and ("\u0600" <= character <= "\u06ff" or "\u0750" <= character <= "\u077f")
                    for character in page_text
                )
                return {
                    "url": current,
                    "http_status": response.status_code,
                    "content_type": content_type,
                "title": " ".join("".join(parser.title).split())[:1000] or None,
                "description": parser.description[:2000] if parser.description else None,
                    "html_lang": parser.html_lang[:32] if parser.html_lang else None,
                    "canonical_url": urljoin(current, parser.canonical_url)[:2048] if parser.canonical_url else None,
                    "meta_robots": parser.meta_robots[:255] if parser.meta_robots else None,
                    "h1_count": parser.h1_count,
                    "word_count": len(visible_words),
                    "persian_script_char_count": persian_script_char_count,
                    "alphabetic_char_count": alphabetic_char_count,
                    "headings": [item[:300] for item in parser.headings[:20]],
                    "links": [urljoin(current, href)[:2048] for href in parser.links[:200]],
                }
    raise ValueError("The page exceeded the redirect limit.")


def create_analysis_run(session: Session, original_url: str) -> AnalysisRun:
    normalized = normalize_url(original_url)
    validate_public_destination(normalized)
    run = AnalysisRun(
        id=str(uuid.uuid4()),
        original_url=original_url,
        normalized_url=normalized,
        root_host=(f"{site_scope(normalized)[0]}:{site_scope(normalized)[1]}" if site_scope(normalized)[1] else site_scope(normalized)[0]),
        mode="LIVE",
        status="QUEUED",
        max_pages=MAX_PAGES_PER_RUN,
        discovered_count=1,
        result_snapshot={"pages": [], "scoring_version": "unscored-v1"},
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def _claim_page(run_id: str, url: str, session_factory: sessionmaker) -> bool:
    """Atomically reserve one unique URL under the run's page budget."""
    from sqlalchemy.exc import IntegrityError

    try:
        with session_factory() as session, session.begin():
            reserved = session.execute(
                update(AnalysisRun)
                .where(AnalysisRun.id == run_id, AnalysisRun.attempted_count < AnalysisRun.max_pages)
                .values(attempted_count=AnalysisRun.attempted_count + 1)
                .returning(AnalysisRun.id)
            ).scalar_one_or_none()
            if reserved is None:
                return False
            session.add(AnalysisPage(run_id=run_id, url=url, status="RUNNING"))
        return True
    except IntegrityError:
        # The unique key and transaction rollback also undo the budget increment.
        return False


def _record_result(run_id: str, page_url: str, result: dict | None, error: str | None, session_factory: sessionmaker) -> None:
    with session_factory() as session, session.begin():
        page = session.execute(
            select(AnalysisPage).where(AnalysisPage.run_id == run_id, AnalysisPage.url == page_url)
        ).scalar_one()
        run = session.get(AnalysisRun, run_id)
        if error:
            page.status = "FAILED"
            page.error = error[:255]
            run.failed_count += 1
        else:
            page.status = "COMPLETED"
            page.final_url = result["url"]
            page.http_status = result["http_status"]
            page.content_type = result["content_type"]
            page.title = result["title"]
            page.description = result["description"]
            page.html_lang = result["html_lang"]
            page.canonical_url = result["canonical_url"]
            page.meta_robots = result["meta_robots"]
            page.h1_count = result["h1_count"]
            page.word_count = result["word_count"]
            page.persian_script_char_count = result["persian_script_char_count"]
            page.alphabetic_char_count = result["alphabetic_char_count"]
            page.headings = result["headings"]
            page.links = result["links"]
            run.successful_count += 1


def run_analysis(run_id: str, session_factory: sessionmaker = SessionLocal, page_fetcher=fetch_page) -> None:
    """Crawl up to ten same-site URLs; retain per-page failures and evidence."""
    with session_factory() as session, session.begin():
        run = session.get(AnalysisRun, run_id)
        if not run or run.status != "QUEUED":
            return
        run.status = "RUNNING"
        run.started_at = datetime.now(timezone.utc)
        root_url = run.normalized_url
        scope = site_scope(root_url)

    queue = deque([root_url])
    discovered = {root_url}
    while queue:
        current = queue.popleft()
        if not _claim_page(run_id, current, session_factory):
            break
        try:
            result = page_fetcher(current, scope)
            _record_result(run_id, current, result, None, session_factory)
            for candidate in result["links"]:
                try:
                    normalized = normalize_url(candidate)
                    if not _is_in_scope(normalized, scope) or normalized in discovered:
                        continue
                    discovered.add(normalized)
                    if len(discovered) <= MAX_DISCOVERED_URLS:
                        queue.append(normalized)
                except UnsafeURL:
                    continue
        except Exception as exc:  # A single page failure must not discard completed pages.
            _record_result(run_id, current, None, str(exc) or exc.__class__.__name__, session_factory)

    with session_factory() as session, session.begin():
        run = session.get(AnalysisRun, run_id)
        run.discovered_count = max(run.discovered_count, len(discovered))
        pages = session.execute(
            select(AnalysisPage).where(AnalysisPage.run_id == run_id).order_by(AnalysisPage.id)
        ).scalars().all()
        snapshot_pages = [
            {
                "url": page.url,
                "final_url": page.final_url,
                "status": page.status,
                "http_status": page.http_status,
                "content_type": page.content_type,
                "title": page.title,
                "description": page.description,
                "html_lang": page.html_lang,
                "canonical_url": page.canonical_url,
                "meta_robots": page.meta_robots,
                "h1_count": page.h1_count,
                "word_count": page.word_count,
                "persian_script_char_count": page.persian_script_char_count,
                "alphabetic_char_count": page.alphabetic_char_count,
                "headings": page.headings,
                "links": page.links,
                "error": page.error,
            }
            for page in pages
        ]
        from radar.domain.services.scoring_service import score_snapshot

        score_data = score_snapshot(
            snapshot_pages,
            root_url=root_url,
            attempted_count=run.attempted_count,
        )
        run.scoring_version = score_data["scoring_version"]
        run.result_snapshot = {"pages": snapshot_pages, **score_data}
        if run.successful_count == 0:
            run.status = "FAILED"
        elif run.failed_count or run.attempted_count < run.discovered_count:
            run.status = "PARTIAL"
        else:
            run.status = "COMPLETED"
        run.completed_at = datetime.now(timezone.utc)
        if run.failed_count:
            run.error_summary = f"{run.failed_count} of {run.attempted_count} attempted pages failed."


def serialize_run(run: AnalysisRun) -> dict:
    return {
        "id": run.id,
        "original_url": run.original_url,
        "normalized_url": run.normalized_url,
        "root_host": run.root_host,
        "mode": run.mode,
        "status": run.status,
        "max_pages": run.max_pages,
        "discovered_count": run.discovered_count,
        "attempted_count": run.attempted_count,
        "successful_count": run.successful_count,
        "failed_count": run.failed_count,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
        "error_summary": run.error_summary,
        "scoring_version": run.scoring_version,
        "result_snapshot": run.result_snapshot,
    }


def load_demo_run() -> dict:
    """Return the checked-in snapshot of a real, previously completed LIVE run.

    This function only reads the local file; it deliberately does not validate
    or fetch the source URL so Demo Mode remains usable without network access.
    """
    data = json.loads(DEMO_RUN_PATH.read_text(encoding="utf-8"))
    if data.get("mode") != "LIVE" or data.get("status") not in {"COMPLETED", "PARTIAL"}:
        raise ValueError("The prepared demo must be a completed LIVE Analysis Run.")
    snapshot = data.get("result_snapshot") or {}
    pages = snapshot.get("pages") or []
    if data.get("successful_count", 0) < 1 or not pages or not snapshot.get("scores"):
        raise ValueError("The prepared demo is missing real page evidence or scores.")
    data["mode"] = "DEMO"
    return data
