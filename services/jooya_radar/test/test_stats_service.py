from datetime import datetime, timedelta, timezone

from radar.domain.models import FrontierStatus, Source, SourceKind, SourceStats, UrlFrontier
from radar.domain.services.stats_service import StatsService


class FakeSourcesRepo:
    def __init__(self, sources):
        self.sources = {s.id: s for s in sources}

    def get(self, source_id: int):
        return self.sources.get(source_id)

    def list(self):
        return list(self.sources.values())


class FakeFrontierRepo:
    def __init__(self, entries):
        self.entries = entries

    def count_all(self, source_id: int) -> int:
        return len([e for e in self.entries if e.source_id == source_id])

    def count_failed(self, source_id: int) -> int:
        return len([e for e in self.entries if e.source_id == source_id and e.status == FrontierStatus.FAILED])

    def counts_by_status(self, source_id: int):
        counts: dict[FrontierStatus, int] = {}
        for entry in self.entries:
            if entry.source_id == source_id:
                counts[entry.status] = counts.get(entry.status, 0) + 1
        return counts

    def last_updated_for_status(self, source_id: int, status: FrontierStatus):
        times = [e.updated_at for e in self.entries if e.source_id == source_id and e.status == status]
        return max(times) if times else None


class FakeStatsRepo:
    def __init__(self):
        self.stats: dict[int, SourceStats] = {}

    def get_by_source_id(self, source_id: int):
        return self.stats.get(source_id)

    def upsert(self, stats: SourceStats) -> SourceStats:
        self.stats[stats.source_id] = stats
        return stats


def make_entry(source_id: int, status: FrontierStatus, updated_at: datetime) -> UrlFrontier:
    return UrlFrontier(
        url=f"https://example.com/{status.value.lower()}",
        source_id=source_id,
        depth=0,
        priority=0,
        status=status,
        updated_at=updated_at,
    )


def test_refresh_stats_for_source_calculates_success_rate_and_timestamps():
    now = datetime.now(timezone.utc)
    source = Source(id=1, name="Example", kind=SourceKind.WEBSITE, seed_url="https://example.com", crawl_policy={})

    entries = [
        make_entry(1, FrontierStatus.DONE, now - timedelta(minutes=10)),
        make_entry(1, FrontierStatus.DONE, now - timedelta(minutes=5)),
        make_entry(1, FrontierStatus.FAILED, now - timedelta(minutes=7)),
    ]

    sources_repo = FakeSourcesRepo([source])
    frontier_repo = FakeFrontierRepo(entries)
    stats_repo = FakeStatsRepo()

    service = StatsService(sources_repo, frontier_repo, stats_repo)
    stats = service.refresh_stats_for_source(source.id)

    assert stats.total_discovered_urls == 3
    assert stats.total_failed_urls == 1
    assert stats.total_scheduled_urls == 2  # scheduled + in_progress + done (only done here)
    assert stats.success_rate == 2 / 3
    assert stats.last_success_at == max(e.updated_at for e in entries if e.status == FrontierStatus.DONE)
    assert stats.last_failure_at == entries[2].updated_at


def test_refresh_stats_for_all_sources_iterates_over_list():
    sources = [
        Source(id=1, name="One", kind=SourceKind.WEBSITE, seed_url="https://one.com", crawl_policy={}),
        Source(id=2, name="Two", kind=SourceKind.WEBSITE, seed_url="https://two.com", crawl_policy={}),
    ]
    sources_repo = FakeSourcesRepo(sources)
    frontier_repo = FakeFrontierRepo([])
    stats_repo = FakeStatsRepo()

    service = StatsService(sources_repo, frontier_repo, stats_repo)
    stats = service.refresh_stats_for_all_sources()

    assert len(stats) == 2
    assert set(stats_repo.stats.keys()) == {1, 2}
