from datetime import datetime, timedelta, timezone

import pytest

from radar.domain.models import FrontierStatus, Source, SourceKind, TaskKind, UrlFrontier
from radar.domain.services.scheduler_service import SchedulerService, SourceNotFoundError


class FakeSourcesRepo:
    def __init__(self, sources: list[Source]):
        self.sources = {s.id: s for s in sources}

    def get(self, source_id: int):
        return self.sources.get(source_id)

    def list(self, *, is_active=None, kind=None):
        sources = list(self.sources.values())
        if is_active is not None:
            sources = [s for s in sources if s.is_active == is_active]
        if kind is not None:
            sources = [s for s in sources if s.kind == kind]
        return sources


class FakeFrontierRepo:
    def __init__(self) -> None:
        self.entries: list[UrlFrontier] = []

    def upsert_frontier_entry(self, **kwargs) -> UrlFrontier:
        force_recrawl = kwargs.pop("force_recrawl", False)
        for entry in self.entries:
            if (
                entry.url == kwargs["url"]
                and entry.source_id == kwargs["source_id"]
                and entry.task_kind == kwargs["task_kind"]
            ):
                if force_recrawl:
                    entry.status = FrontierStatus.SCHEDULED
                    entry.fail_count = 0
                    entry.last_http_status = None
                    entry.last_error_code = None
                    entry.error_category = None
                else:
                    entry.status = kwargs.get("status", entry.status)
                entry.priority = kwargs.get("priority", entry.priority)
                entry.scheduled_for = kwargs.get("scheduled_for")
                entry.last_scheduled_at = datetime.now(timezone.utc)
                return entry
        entry = UrlFrontier(**kwargs)
        entry.last_scheduled_at = datetime.now(timezone.utc)
        entry.updated_at = entry.updated_at or datetime.now(timezone.utc)
        self.entries.append(entry)
        return entry

    def upsert_frontier_entries(self, entries: list[dict], *, now=None, return_rows: bool = False):
        rows = [self.upsert_frontier_entry(**entry) for entry in entries]
        if return_rows:
            return rows
        return []

    def list_for_recrawl(self, source_id: int, limit: int, ready_at: datetime):
        candidates = [
            e
            for e in self.entries
            if e.source_id == source_id
            and e.status in (FrontierStatus.DONE, FrontierStatus.FAILED)
            and e.updated_at <= ready_at
        ]
        return candidates[:limit]

    def mark_scheduled(self, entry: UrlFrontier, scheduled_for: datetime) -> UrlFrontier:
        entry.status = FrontierStatus.SCHEDULED
        entry.scheduled_for = scheduled_for
        entry.last_scheduled_at = datetime.now(timezone.utc)
        entry.updated_at = datetime.now(timezone.utc)
        return entry

    def count_all(self, source_id: int) -> int:
        return len([entry for entry in self.entries if entry.source_id == source_id])


class StubDiscoveryService:
    def __init__(self, seeds: list[str] | None = None) -> None:
        self._seeds = seeds or ["https://example.com/a", "https://example.com/b"]

    def generate_seed_urls(self, source: Source) -> list[str]:
        return list(self._seeds)


def make_source(id: int, active: bool = True) -> Source:
    return Source(
        id=id,
        name=f"Source{id}",
        kind=SourceKind.WEBSITE,
        seed_url="https://example.com",
        crawl_policy={},
        priority=0,
        is_active=active,
    )


def test_schedule_seeds_for_active_source_adds_entries():
    source = make_source(1)
    sources_repo = FakeSourcesRepo([source])
    frontier_repo = FakeFrontierRepo()
    discovery_service = StubDiscoveryService()
    scheduler = SchedulerService(
        sources_repo,
        frontier_repo,
        discovery_service,
        max_seeds_per_run=2,
    )

    now = datetime.now(timezone.utc)
    scheduled = scheduler.schedule_seeds_for_source(source.id, now, remaining_global=10)

    assert scheduled == 2
    assert len(frontier_repo.entries) == 2
    assert all(entry.status == FrontierStatus.SCHEDULED for entry in frontier_repo.entries)
    assert all(entry.task_kind == TaskKind.PAGE for entry in frontier_repo.entries)
    assert all(entry.scheduled_for == now for entry in frontier_repo.entries)


def test_schedule_recrawl_respects_recrawl_policy_and_status():
    source = make_source(2)
    source.crawl_policy["default_recrawl_seconds"] = 60
    sources_repo = FakeSourcesRepo([source])
    frontier_repo = FakeFrontierRepo()

    old_time = datetime.now(timezone.utc) - timedelta(minutes=5)
    ready_entry = UrlFrontier(
        url="https://example.com/old",
        source_id=source.id,
        depth=0,
        priority=0,
        status=FrontierStatus.DONE,
        updated_at=old_time,
    )
    frontier_repo.entries.append(ready_entry)

    recent_entry = UrlFrontier(
        url="https://example.com/recent",
        source_id=source.id,
        depth=0,
        priority=0,
        status=FrontierStatus.DONE,
        updated_at=datetime.now(timezone.utc),
    )
    frontier_repo.entries.append(recent_entry)

    scheduler = SchedulerService(sources_repo, frontier_repo, StubDiscoveryService(), max_recrawl_per_run=5)
    now = datetime.now(timezone.utc)
    recrawled = scheduler.schedule_recrawl_for_source(source, now, remaining_global=10)

    assert recrawled == 1
    assert ready_entry.status == FrontierStatus.SCHEDULED
    assert ready_entry.scheduled_for == now
    assert recent_entry.status == FrontierStatus.DONE


def test_run_scheduler_iteration_skips_inactive_sources():
    active = make_source(3, active=True)
    inactive = make_source(4, active=False)
    sources_repo = FakeSourcesRepo([active, inactive])
    frontier_repo = FakeFrontierRepo()
    scheduler = SchedulerService(sources_repo, frontier_repo, StubDiscoveryService(), max_seeds_per_run=1)

    result = scheduler.run_scheduler_iteration(now=datetime.now(timezone.utc))

    assert result["sources"] == 1
    assert result["scheduled"] == 1
    assert all(entry.source_id == active.id for entry in frontier_repo.entries)


def test_upsert_keeps_distinct_entries_for_different_task_kind():
    source = make_source(5)
    frontier_repo = FakeFrontierRepo()

    frontier_repo.upsert_frontier_entry(
        url="https://example.com/shared",
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=1,
        status=FrontierStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc),
    )
    frontier_repo.upsert_frontier_entry(
        url="https://example.com/shared",
        source_id=source.id,
        task_kind=TaskKind.SITEMAP_URLSET,
        depth=1,
        priority=2,
        status=FrontierStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc),
    )

    frontier_repo.upsert_frontier_entry(
        url="https://example.com/shared",
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=3,
        status=FrontierStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc),
    )

    assert len(frontier_repo.entries) == 2
    assert {entry.task_kind for entry in frontier_repo.entries} == {TaskKind.PAGE, TaskKind.SITEMAP_URLSET}


def test_force_recrawl_uses_upsert_with_force_flag():
    source = make_source(6)
    sources_repo = FakeSourcesRepo([source])
    frontier_repo = FakeFrontierRepo()

    ready_entry = UrlFrontier(
        url="https://example.com/force",
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=0,
        status=FrontierStatus.FAILED,
        fail_count=3,
        last_http_status=500,
        last_error_code="TIMEOUT",
        updated_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    frontier_repo.entries.append(ready_entry)

    scheduler = SchedulerService(sources_repo, frontier_repo, StubDiscoveryService())
    now = datetime.now(timezone.utc)

    count = scheduler.force_recrawl(source.id, now, limit=10)

    assert count == 1
    assert ready_entry.status == FrontierStatus.SCHEDULED
    assert ready_entry.scheduled_for == now
    assert ready_entry.fail_count == 0
    assert ready_entry.last_http_status is None
    assert ready_entry.last_error_code is None


def test_upsert_conflict_without_force_recrawl_keeps_error_fields():
    source = make_source(7)
    frontier_repo = FakeFrontierRepo()

    existing = UrlFrontier(
        url="https://example.com/conflict",
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=1,
        status=FrontierStatus.FAILED,
        fail_count=2,
        last_http_status=429,
        last_error_code="RATE_LIMIT",
        updated_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    frontier_repo.entries.append(existing)

    updated = frontier_repo.upsert_frontier_entry(
        url=existing.url,
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=5,
        status=FrontierStatus.SCHEDULED,
        scheduled_for=datetime.now(timezone.utc),
        force_recrawl=False,
    )

    assert updated.status == FrontierStatus.SCHEDULED
    assert updated.fail_count == 2
    assert updated.last_http_status == 429
    assert updated.last_error_code == "RATE_LIMIT"


def test_upsert_conflict_with_force_recrawl_resets_error_fields():
    source = make_source(8)
    frontier_repo = FakeFrontierRepo()

    existing = UrlFrontier(
        url="https://example.com/conflict-force",
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=1,
        status=FrontierStatus.FAILED,
        fail_count=4,
        last_http_status=503,
        last_error_code="UPSTREAM",
        updated_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    frontier_repo.entries.append(existing)

    updated = frontier_repo.upsert_frontier_entry(
        url=existing.url,
        source_id=source.id,
        task_kind=TaskKind.PAGE,
        depth=0,
        priority=5,
        status=FrontierStatus.FAILED,
        scheduled_for=datetime.now(timezone.utc),
        force_recrawl=True,
    )

    assert updated.status == FrontierStatus.SCHEDULED
    assert updated.fail_count == 0
    assert updated.last_http_status is None
    assert updated.last_error_code is None


def test_force_recrawl_raises_not_found_for_unknown_source():
    scheduler = SchedulerService(FakeSourcesRepo([]), FakeFrontierRepo(), StubDiscoveryService())

    with pytest.raises(SourceNotFoundError):
        scheduler.force_recrawl(999, datetime.now(timezone.utc))


def test_force_recrawl_logs_noop_when_no_candidates(caplog):
    source = make_source(9)
    scheduler = SchedulerService(FakeSourcesRepo([source]), FakeFrontierRepo(), StubDiscoveryService())

    with caplog.at_level("INFO"):
        count = scheduler.force_recrawl(source.id, datetime.now(timezone.utc))

    assert count == 0
    assert "Force recrawl no-op: no eligible recrawl candidates" in caplog.text
