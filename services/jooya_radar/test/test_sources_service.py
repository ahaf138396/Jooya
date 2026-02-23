from datetime import datetime, timezone

import pytest

from radar.domain.models import Source, SourceKind
from radar.domain.services.sources_service import SourcesService


class FakeSourcesRepo:
    def __init__(self) -> None:
        self.sources: dict[int, Source] = {}
        self.next_id = 1

    def create(self, source: Source) -> Source:
        source.id = self.next_id
        self.next_id += 1
        self.sources[source.id] = source
        return source

    def get(self, source_id: int) -> Source | None:
        return self.sources.get(source_id)

    def get_by_seed_and_kind(self, seed_url: str, kind: SourceKind) -> Source | None:
        for src in self.sources.values():
            if src.seed_url == seed_url and src.kind == kind:
                return src
        return None

    def list(self, *, is_active: bool | None = None, kind: SourceKind | None = None):
        sources = list(self.sources.values())
        if is_active is not None:
            sources = [s for s in sources if s.is_active == is_active]
        if kind is not None:
            sources = [s for s in sources if s.kind == kind]
        return sources

    def update(self, source: Source, **updates) -> Source:
        for key, value in updates.items():
            setattr(source, key, value)
        source.updated_at = datetime.now(timezone.utc)
        return source


def test_create_source_merges_defaults_and_category_policy():
    repo = FakeSourcesRepo()
    service = SourcesService(repo)

    created = service.create_source(
        name="Example",
        kind=SourceKind.WEBSITE,
        seed_url="https://example.com",
        category="news",
        crawl_policy={"max_depth": 2},
    )

    assert created.id == 1
    assert created.crawl_policy["max_depth"] == 2
    assert created.crawl_policy["respect_robots"] is True
    assert created.crawl_policy["default_recrawl_seconds"] == 43200


def test_create_source_prevents_duplicates():
    repo = FakeSourcesRepo()
    service = SourcesService(repo)

    service.create_source(
        name="Example",
        kind=SourceKind.API,
        seed_url="https://api.example.com",
    )

    with pytest.raises(ValueError):
        service.create_source(
            name="Example 2",
            kind=SourceKind.API,
            seed_url="https://api.example.com",
        )


def test_update_source_validates_seed_url():
    repo = FakeSourcesRepo()
    service = SourcesService(repo)
    created = service.create_source(
        name="Example",
        kind=SourceKind.RSS,
        seed_url="https://rss.example.com/feed",
    )

    with pytest.raises(ValueError):
        service.update_source(created.id, seed_url="invalid-url")