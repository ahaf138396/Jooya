from __future__ import annotations

import json
from enum import Enum
from pathlib import Path
from typing import Any, get_args, get_origin

from pydantic import BaseModel
from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.sql.schema import Column

from radar.api import schemas
from radar.domain import models


REPO_ROOT = Path(__file__).resolve().parents[3]
OPENAPI_PATH = REPO_ROOT / "contracts" / "api" / "v1" / "openapi.json"


TYPE_COMPATIBILITY = {
    Integer: {int},
    String: {str},
    Text: {str},
    Boolean: {bool},
    DateTime: {"datetime"},
    Float: {float},
}


def _python_type_set(annotation: Any) -> set[Any]:
    origin = get_origin(annotation)
    if origin is dict:
        return {dict}
    if annotation is Any:
        return {Any}
    if origin is None:
        if isinstance(annotation, type) and issubclass(annotation, Enum):
            return {str}
        module = getattr(annotation, "__module__", "")
        name = getattr(annotation, "__name__", "")
        if module == "datetime" and name == "datetime":
            return {"datetime"}
        if module == "pydantic.networks" and name == "HttpUrl":
            return {str}
        if module == "pydantic.types" and name == "AwareDatetime":
            return {"datetime"}
        return {annotation}
    return {item for arg in get_args(annotation) if arg is not type(None) for item in _python_type_set(arg)}


def _field_allows_null(schema_model: type[BaseModel], field_name: str) -> bool:
    field = schema_model.model_fields[field_name]
    if field.default is None:
        return True
    return type(None) in get_args(field.annotation)


def _assert_api_field_matches_db_column(schema_model: type[BaseModel], db_column: Column[Any], field_name: str) -> None:
    assert field_name in schema_model.model_fields, f"{schema_model.__name__}.{field_name} is missing"
    api_field = schema_model.model_fields[field_name]

    db_python_types: set[Any] = set()
    for db_type, python_types in TYPE_COMPATIBILITY.items():
        if isinstance(db_column.type, db_type):
            db_python_types |= python_types
    if not db_python_types:
        try:
            db_python_types.add(db_column.type.python_type)
        except NotImplementedError:
            db_python_types.add(dict if db_column.type.__class__.__name__ in {"JSON", "JSONB"} else Any)

    api_python_types = _python_type_set(api_field.annotation)
    assert Any in api_python_types or api_python_types & db_python_types, (
        f"{schema_model.__name__}.{field_name} type {api_field.annotation!r} does not match "
        f"database column {db_column.table.name}.{db_column.name} type {db_column.type!r}"
    )

    if db_column.nullable:
        assert _field_allows_null(schema_model, field_name), (
            f"{schema_model.__name__}.{field_name} should allow null because "
            f"{db_column.table.name}.{db_column.name} is nullable"
        )
    else:
        assert field_name in schema_model.model_fields, f"Required DB column {db_column.name} is not surfaced"


def _load_contract_schema(schema_name: str) -> dict[str, Any]:
    contract = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    return contract["components"]["schemas"][schema_name]


def test_source_api_fields_match_db_columns_for_types_nullability_and_names() -> None:
    table = models.Source.__table__.columns
    for field_name in (
        "id",
        "name",
        "kind",
        "seed_url",
        "sitemap_url",
        "language",
        "category",
        "priority",
        "is_active",
        "crawl_policy",
        "created_at",
        "updated_at",
    ):
        _assert_api_field_matches_db_column(schemas.SourceRead, table[field_name], field_name)

    required = set(_load_contract_schema("SourceRead")["required"])
    assert {"id", "name", "kind", "seed_url", "is_active", "created_at", "updated_at"} <= required
    assert "sitemap_url" not in required and "language" not in required and "category" not in required


def test_frontier_api_fields_match_db_columns_for_enums_nullability_and_names() -> None:
    table = models.UrlFrontier.__table__.columns
    for field_name in ("id", "url", "source_id", "depth", "priority", "status", "error_category"):
        _assert_api_field_matches_db_column(schemas.FrontierEntry, table[field_name], field_name)

    contract = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    assert contract["components"]["schemas"]["FrontierStatus"]["enum"] == [status.value for status in models.FrontierStatus]
    assert contract["components"]["schemas"]["ErrorCategory"]["enum"] == [category.value for category in models.ErrorCategory]
    assert "error_category" not in contract["components"]["schemas"]["FrontierEntry"]["required"]


def test_stats_api_fields_match_db_columns_for_types_nullability_and_names() -> None:
    table = models.SourceStats.__table__.columns
    for field_name in (
        "source_id",
        "total_discovered_urls",
        "total_scheduled_urls",
        "total_failed_urls",
        "success_rate",
        "last_success_at",
        "last_failure_at",
        "updated_at",
    ):
        _assert_api_field_matches_db_column(schemas.StatsRead, table[field_name], field_name)

    required = set(_load_contract_schema("StatsRead")["required"])
    assert {"source_id", "total_discovered_urls", "total_scheduled_urls", "total_failed_urls", "updated_at"} <= required
    assert "success_rate" not in required and "last_success_at" not in required and "last_failure_at" not in required


def test_openapi_schema_names_use_api_snake_case_and_db_table_names_stay_stable() -> None:
    contract = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    source_fields = set(contract["components"]["schemas"]["SourceRead"]["properties"])
    frontier_fields = set(contract["components"]["schemas"]["FrontierEntry"]["properties"])
    stats_fields = set(contract["components"]["schemas"]["StatsRead"]["properties"])

    assert source_fields <= set(models.Source.__table__.columns.keys())
    assert frontier_fields <= set(models.UrlFrontier.__table__.columns.keys())
    assert stats_fields <= set(models.SourceStats.__table__.columns.keys())
    assert models.Source.__tablename__ == "sources"
    assert models.UrlFrontier.__tablename__ == "urls_frontier"
    assert models.SourceStats.__tablename__ == "source_stats"
