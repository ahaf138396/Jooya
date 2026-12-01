from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from pydantic import BaseModel

from radar.api import schemas
from radar.api.routes import debug, scheduler, sources, stats
from radar.api.routes.analysis_runs import AnalysisRunRead
from radar.domain.models import ErrorCategory, FrontierStatus, Source, SourceKind, SourceStats, UrlFrontier


REPO_ROOT = Path(__file__).resolve().parents[3]
OPENAPI_PATH = REPO_ROOT / "contracts" / "api" / "v1" / "openapi.json"


def _load_openapi() -> dict[str, Any]:
    assert OPENAPI_PATH.exists(), f"Missing OpenAPI contract at {OPENAPI_PATH}"
    return json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))


def _response_schema(contract: dict[str, Any], path: str, method: str = "get") -> dict[str, Any]:
    return contract["paths"][path][method]["responses"]["200"]["content"]["application/json"]["schema"]


def _resolve_ref(contract: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    if "$ref" not in schema:
        return schema
    prefix = "#/components/schemas/"
    ref = schema["$ref"]
    assert ref.startswith(prefix), f"Unsupported ref: {ref}"
    return contract["components"]["schemas"][ref.removeprefix(prefix)]


def _allows_null(schema: dict[str, Any]) -> bool:
    if schema.get("type") == "null":
        return True
    return any(option.get("type") == "null" for option in schema.get("anyOf", []))


def _validate_value(contract: dict[str, Any], schema: dict[str, Any], value: Any, path: str = "$") -> None:
    schema = _resolve_ref(contract, schema)
    if "anyOf" in schema:
        errors: list[str] = []
        for option in schema["anyOf"]:
            try:
                _validate_value(contract, option, value, path)
                return
            except AssertionError as exc:
                errors.append(str(exc))
        raise AssertionError(f"{path} did not match anyOf: {errors}")

    expected_type = schema.get("type")
    if expected_type == "null":
        assert value is None, f"{path} expected null, got {type(value).__name__}"
        return
    if value is None:
        assert _allows_null(schema), f"{path} is not nullable"
        return

    if expected_type == "object":
        assert isinstance(value, dict), f"{path} expected object, got {type(value).__name__}"
        required = schema.get("required", [])
        missing = [field for field in required if field not in value]
        assert not missing, f"{path} missing required fields: {missing}"
        properties = schema.get("properties", {})
        for field, field_schema in properties.items():
            if field in value:
                _validate_value(contract, field_schema, value[field], f"{path}.{field}")
        return

    if expected_type == "array":
        assert isinstance(value, list), f"{path} expected array, got {type(value).__name__}"
        item_schema = schema.get("items", {})
        for index, item in enumerate(value):
            _validate_value(contract, item_schema, item, f"{path}[{index}]")
        return

    if expected_type == "string":
        assert isinstance(value, str), f"{path} expected string, got {type(value).__name__}"
        if "enum" in schema:
            assert value in schema["enum"], f"{path} value {value!r} not in enum {schema['enum']}"
        if "const" in schema:
            assert value == schema["const"], f"{path} expected const {schema['const']!r}, got {value!r}"
        if "minLength" in schema:
            assert len(value) >= schema["minLength"], f"{path} shorter than minLength"
        return

    if expected_type == "integer":
        assert isinstance(value, int) and not isinstance(value, bool), f"{path} expected integer, got {type(value).__name__}"
        if "minimum" in schema:
            assert value >= schema["minimum"], f"{path} below minimum {schema['minimum']}"
        if "exclusiveMinimum" in schema:
            assert value > schema["exclusiveMinimum"], f"{path} not above exclusiveMinimum {schema['exclusiveMinimum']}"
        return

    if expected_type == "number":
        assert isinstance(value, (int, float)) and not isinstance(value, bool), f"{path} expected number, got {type(value).__name__}"
        if "minimum" in schema:
            assert value >= schema["minimum"], f"{path} below minimum {schema['minimum']}"
        if "maximum" in schema:
            assert value <= schema["maximum"], f"{path} above maximum {schema['maximum']}"
        return

    if expected_type == "boolean":
        assert isinstance(value, bool), f"{path} expected boolean, got {type(value).__name__}"
        return

    raise AssertionError(f"{path} has unsupported schema type {expected_type!r}: {schema}")


def _dump_response(model: type[BaseModel], value: Any) -> Any:
    if isinstance(value, list):
        return [model.model_validate(item).model_dump(mode="json") for item in value]
    return model.model_validate(value).model_dump(mode="json")


def _sample_source() -> Source:
    now = datetime.now(timezone.utc)
    return Source(
        id=1,
        name="Example News",
        kind=SourceKind.WEBSITE,
        seed_url="https://example.com/",
        sitemap_url=None,
        language="en",
        category="news",
        priority=5,
        is_active=True,
        crawl_policy={"respect_robots": True},
        created_at=now,
        updated_at=now,
    )


def _sample_stats() -> SourceStats:
    now = datetime.now(timezone.utc)
    return SourceStats(
        source_id=1,
        total_discovered_urls=7,
        total_scheduled_urls=5,
        total_failed_urls=1,
        success_rate=0.75,
        last_success_at=now,
        last_failure_at=None,
        updated_at=now,
    )


class FakeSourcesService:
    def __init__(self, source: Source) -> None:
        self.source = source

    def get(self, source_id: int) -> Source | None:
        return self.source if source_id == self.source.id else None

    def list_sources_paginated(self, **_: Any) -> dict[str, Any]:
        return {"items": [self.source], "total_count": 1, "page": 1, "page_size": 20}


class FakeStatsService:
    def __init__(self, source_stats: SourceStats) -> None:
        self.source_stats = source_stats

    def refresh_stats_for_source(self, source_id: int) -> SourceStats:
        assert source_id == self.source_stats.source_id
        return self.source_stats

    def refresh_stats_for_all_sources(self) -> list[SourceStats]:
        return [self.source_stats]


class FakeFrontierRepo:
    def sample(self, **_: Any) -> list[UrlFrontier]:
        return [
            UrlFrontier(
                id=11,
                url="https://example.com/article",
                source_id=1,
                depth=1,
                priority=3,
                status=FrontierStatus.FAILED,
                error_category=ErrorCategory.TIMEOUT,
            )
        ]


class FakeSchedulerService:
    unit_of_work = None
    max_global_per_run = 100

    def __init__(self) -> None:
        self.frontier_repo = FakeFrontierRepo()

    def schedule_seeds_for_source(self, **_: Any) -> int:
        return 2

    def run_scheduler_iteration(self, **_: Any) -> dict[str, int]:
        return {"sources": 1, "scheduled": 2}

    def force_recrawl(self, *_: Any, **__: Any) -> int:
        return 4


def test_sources_endpoints_return_payloads_matching_openapi_contract() -> None:
    contract = _load_openapi()
    source = _sample_source()
    source_service = FakeSourcesService(source)

    source_payload = _dump_response(schemas.SourceRead, sources.get_source(1, source_service))
    _validate_value(contract, _response_schema(contract, "/api/radar/v1/sources/{source_id}"), source_payload)

    list_payload = schemas.SourceListResponse.model_validate(sources.list_sources(sources_service=source_service)).model_dump(mode="json")
    _validate_value(contract, _response_schema(contract, "/api/radar/v1/sources"), list_payload)


def test_stats_endpoints_return_payloads_matching_openapi_contract() -> None:
    contract = _load_openapi()
    stats_service = FakeStatsService(_sample_stats())

    source_stats_payload = _dump_response(schemas.StatsRead, sources.get_source_stats(1, stats_service))
    _validate_value(contract, _response_schema(contract, "/api/radar/v1/sources/{source_id}/stats"), source_stats_payload)

    all_stats_payload = _dump_response(schemas.StatsRead, stats.list_source_stats(stats_service))
    _validate_value(contract, _response_schema(contract, "/api/radar/v1/stats/sources"), all_stats_payload)


def test_frontier_and_scheduler_endpoints_return_payloads_matching_openapi_contract() -> None:
    contract = _load_openapi()
    scheduler_service = FakeSchedulerService()
    request = SimpleNamespace(state=SimpleNamespace(trace_id="00000000-0000-0000-0000-000000000001"))

    frontier_payload = _dump_response(schemas.FrontierEntry, debug.frontier_sample(scheduler=scheduler_service))
    _validate_value(contract, _response_schema(contract, "/api/radar/v1/debug/frontier/sample"), frontier_payload)

    run_payload = scheduler.run_scheduler_once(request, scheduler_service).model_dump(mode="json")
    _validate_value(contract, _response_schema(contract, "/api/radar/v1/scheduler/run-once", "post"), run_payload)

    force_payload = scheduler.force_recrawl(1, request, scheduler_service).model_dump(mode="json")
    _validate_value(
        contract,
        _response_schema(contract, "/api/radar/v1/scheduler/source/{source_id}/force-recrawl", "post"),
        force_payload,
    )

    reschedule_payload = sources.reschedule_seeds(1, scheduler_service).model_dump(mode="json")
    _validate_value(
        contract,
        _response_schema(contract, "/api/radar/v1/sources/{source_id}/reschedule-seeds", "post"),
        reschedule_payload,
    )


def test_analysis_run_response_matches_openapi_contract() -> None:
    contract = _load_openapi()
    payload = {
        "id": "00000000-0000-0000-0000-000000000001",
        "original_url": "https://example.com",
        "normalized_url": "https://example.com/",
        "root_host": "example.com:443",
        "mode": "LIVE",
        "status": "COMPLETED",
        "max_pages": 10,
        "discovered_count": 1,
        "attempted_count": 1,
        "successful_count": 1,
        "failed_count": 0,
        "started_at": "2026-12-01T10:00:00Z",
        "completed_at": "2026-12-01T10:00:02Z",
        "error_summary": None,
        "scoring_version": "rules-v1",
        "result_snapshot": {
            "scoring_version": "rules-v1",
            "scores": {"overall": 75.0, "categories": {}},
            "coverage": {"pages_attempted": 1, "pages_analyzed": 1},
            "findings": [],
            "pages": [{
                "url": "https://example.com/",
                "final_url": "https://example.com/",
                "status": "COMPLETED",
                "http_status": 200,
                "content_type": "text/html",
                "title": "Example",
                "description": None,
                "html_lang": "fa",
                "canonical_url": "https://example.com/",
                "meta_robots": None,
                "h1_count": 1,
                "word_count": 8,
                "persian_script_char_count": 20,
                "alphabetic_char_count": 25,
                "internal_link_count": 1,
                "inbound_internal_link_count": 0,
                "headings": ["Welcome"],
                "links": [],
                "error": None,
            }],
        },
    }
    validated = AnalysisRunRead.model_validate(payload).model_dump(mode="json")
    response_schema = (
        contract["paths"]["/api/radar/v1/analysis-runs/{run_id}"]["get"]
        ["responses"]["200"]["content"]["application/json"]["schema"]
    )
    _validate_value(contract, response_schema, validated)

    list_schema = _response_schema(contract, "/api/radar/v1/analysis-runs")
    _validate_value(contract, list_schema, {"items": [validated]})
