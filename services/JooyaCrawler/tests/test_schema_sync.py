import re
from pathlib import Path

from crawler.contracts.radar_enums import ErrorCategory, FrontierStatus, TaskKind


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _load_structure_only_sql() -> str:
    schema_path = _repo_root() / "core" / "configs" / "structure_only.sql"
    assert schema_path.exists(), f"Missing schema file: {schema_path}"
    return schema_path.read_text(encoding="utf-8")


def _load_radar_migration_sql() -> str:
    migration_dir = _repo_root() / "services" / "jooya_radar" / "alembic" / "versions"
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(migration_dir.glob("*.py")))


def _extract_enum_values(schema_sql: str, enum_name: str) -> list[str]:
    pattern = rf"CREATE TYPE public\.{enum_name} AS ENUM \((?P<body>.*?)\);"
    match = re.search(pattern, schema_sql, flags=re.DOTALL)
    assert match is not None, f"Enum public.{enum_name} not found in structure_only.sql"
    body = match.group("body")
    return re.findall(r"'([^']+)'", body)


def _extract_table_columns(schema_sql: str, table_name: str) -> dict[str, str]:
    pattern = rf"CREATE TABLE public\.{table_name} \((?P<body>.*?)\n\);"
    match = re.search(pattern, schema_sql, flags=re.DOTALL)
    assert match is not None, f"Table public.{table_name} not found in structure_only.sql"
    columns: dict[str, str] = {}
    for raw_line in match.group("body").splitlines():
        line = raw_line.strip().rstrip(",")
        if not line or line.startswith("CONSTRAINT"):
            continue
        column_name = line.split()[0].strip('"')
        columns[column_name] = line
    return columns


def _column_exists_after_latest_migrations(schema_sql: str, table_name: str, column_name: str) -> bool:
    columns = _extract_table_columns(schema_sql, table_name)
    if column_name in columns:
        return True
    migration_sql = _load_radar_migration_sql()
    return (
        f'op.add_column("{table_name}", sa.Column("{column_name}"' in migration_sql
        or f"ADD COLUMN IF NOT EXISTS {column_name}" in migration_sql
    )


def test_radar_runtime_enums_match_db_schema() -> None:
    schema_sql = _load_structure_only_sql()

    assert _extract_enum_values(schema_sql, "frontierstatus") == [status.value for status in FrontierStatus]
    assert _extract_enum_values(schema_sql, "taskkind") == [kind.value for kind in TaskKind]
    assert _extract_enum_values(schema_sql, "errorcategory") == [category.value for category in ErrorCategory]


def test_crawler_runtime_frontier_table_contract_matches_db_schema() -> None:
    schema_sql = _load_structure_only_sql()
    columns = _extract_table_columns(schema_sql, "urls_frontier")

    expected_columns = {
        "id": ("integer", "NOT NULL"),
        "url": ("text", "NOT NULL"),
        "source_id": ("integer", "NOT NULL"),
        "depth": ("integer", "DEFAULT 0"),
        "priority": ("integer", "DEFAULT 0"),
        "status": ("public.frontierstatus", "DEFAULT 'PENDING'::public.frontierstatus"),
        "task_kind": ("public.taskkind", "DEFAULT 'PAGE'::public.taskkind", "NOT NULL"),
        "scheduled_for": ("timestamp with time zone",),
        "last_scheduled_at": ("timestamp with time zone",),
        "fail_count": ("integer", "DEFAULT 0"),
        "last_http_status": ("integer",),
        "last_error_code": ("character varying(50)",),
        "error_category": ("public.errorcategory",),
    }
    for column_name, expected_fragments in expected_columns.items():
        assert column_name in columns, f"urls_frontier.{column_name} missing from structure_only.sql"
        for fragment in expected_fragments:
            assert fragment in columns[column_name], f"urls_frontier.{column_name} should include {fragment!r}"

    assert _column_exists_after_latest_migrations(schema_sql, "urls_frontier", "correlation_id")
    assert "CONSTRAINT uq_frontier_url_task_kind" in schema_sql
    assert "UNIQUE (url, task_kind)" in schema_sql
    assert "fail_count integer DEFAULT 0" in schema_sql
    assert "created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP" in schema_sql
    assert "updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP" in schema_sql
    assert "FOREIGN KEY (source_id) REFERENCES public.sources(id)" in schema_sql


def test_global_frontier_source_link_table_is_in_schema_and_migration() -> None:
    schema_sql = _load_structure_only_sql()
    columns = _extract_table_columns(schema_sql, "frontier_url_sources")
    migration_sql = _load_radar_migration_sql()

    assert set(columns) == {"frontier_id", "source_id", "discovered_at"}
    assert "PRIMARY KEY (frontier_id, source_id)" in schema_sql
    assert "REFERENCES public.urls_frontier(id) ON DELETE CASCADE" in schema_sql
    assert 'op.create_table(\n        "frontier_url_sources"' in migration_sql
    assert "INSERT INTO frontier_url_sources (frontier_id, source_id, discovered_at)" in migration_sql


def test_crawler_runtime_sources_table_contract_matches_db_schema() -> None:
    schema_sql = _load_structure_only_sql()
    columns = _extract_table_columns(schema_sql, "sources")

    expected_columns = {
        "id": ("integer", "NOT NULL"),
        "name": ("character varying(255)", "NOT NULL"),
        "kind": ("public.sourcekind", "NOT NULL"),
        "seed_url": ("character varying(2048)", "NOT NULL"),
        "sitemap_url": ("character varying(2048)",),
        "language": ("character varying(10)",),
        "category": ("character varying(50)",),
        "priority": ("integer", "DEFAULT 0"),
        "is_active": ("boolean", "DEFAULT true"),
        "crawl_policy": ("jsonb",),
    }
    for column_name, expected_fragments in expected_columns.items():
        assert column_name in columns, f"sources.{column_name} missing from structure_only.sql"
        for fragment in expected_fragments:
            assert fragment in columns[column_name], f"sources.{column_name} should include {fragment!r}"

    assert _extract_enum_values(schema_sql, "sourcekind") == ["WEBSITE", "RSS", "API"]


def test_crawler_runtime_stats_table_contract_matches_db_schema() -> None:
    schema_sql = _load_structure_only_sql()
    columns = _extract_table_columns(schema_sql, "source_stats")

    expected_columns = {
        "source_id": ("integer",),
        "total_discovered_urls": ("integer", "DEFAULT 0"),
        "total_scheduled_urls": ("integer", "DEFAULT 0"),
        "total_failed_urls": ("integer", "DEFAULT 0"),
        "success_rate": ("double precision",),
        "last_success_at": ("timestamp with time zone",),
        "last_failure_at": ("timestamp with time zone",),
        "updated_at": ("timestamp with time zone",),
    }
    for column_name, expected_fragments in expected_columns.items():
        assert column_name in columns, f"source_stats.{column_name} missing from structure_only.sql"
        for fragment in expected_fragments:
            assert fragment in columns[column_name], f"source_stats.{column_name} should include {fragment!r}"

    assert "CONSTRAINT source_stats_source_id_key UNIQUE (source_id)" in schema_sql
    assert "FOREIGN KEY (source_id) REFERENCES public.sources(id)" in schema_sql
