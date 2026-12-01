from __future__ import annotations

import ast
from pathlib import Path

from radar.domain.models import ErrorCategory, FrontierStatus, Source, SourceKind, SourceStats, TaskKind, UrlFrontier


REPO_ROOT = Path(__file__).resolve().parents[3]
MIGRATIONS_DIR = REPO_ROOT / "services" / "jooya_radar" / "alembic" / "versions"
STRUCTURE_SQL = REPO_ROOT / "core" / "configs" / "structure_only.sql"


def _migration_modules() -> list[tuple[Path, ast.Module]]:
    modules: list[tuple[Path, ast.Module]] = []
    for path in sorted(MIGRATIONS_DIR.glob("*.py")):
        modules.append((path, ast.parse(path.read_text(encoding="utf-8"), filename=str(path))))
    assert modules, f"No Alembic migrations found in {MIGRATIONS_DIR}"
    return modules


def _literal_assignment(module: ast.Module, name: str) -> str | None:
    for node in module.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id == name for target in node.targets):
                value = ast.literal_eval(node.value)
                assert value is None or isinstance(value, str), f"{name} must be a string or None"
                return value
    raise AssertionError(f"Missing migration assignment: {name}")


def _function_node(module: ast.Module, name: str) -> ast.FunctionDef:
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise AssertionError(f"Missing migration function: {name}")


def _called_op_names(function: ast.FunctionDef) -> set[str]:
    calls: set[str] = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id == "op":
                calls.add(node.func.attr)
    return calls


def test_migration_revisions_form_single_forward_apply_chain_with_downgrades() -> None:
    modules = _migration_modules()
    revisions = {_literal_assignment(module, "revision"): path for path, module in modules}
    down_revisions = {_literal_assignment(module, "revision"): _literal_assignment(module, "down_revision") for _, module in modules}

    heads = [revision for revision, down_revision in down_revisions.items() if revision not in set(down_revisions.values())]
    roots = [revision for revision, down_revision in down_revisions.items() if down_revision is None]

    assert len(revisions) == len(modules), "Migration revisions must be unique"
    assert roots == ["20260506_101500"]
    assert heads == ["20261201_132100"]

    seen: list[str] = []
    current: str | None = heads[0]
    while current is not None:
        seen.append(current)
        current = down_revisions[current]
    assert set(seen) == set(revisions), "Every migration must be reachable from the latest head"

    for path, module in modules:
        upgrade = _function_node(module, "upgrade")
        downgrade = _function_node(module, "downgrade")
        assert _called_op_names(upgrade), f"{path.name} upgrade() must execute Alembic operations"
        assert _called_op_names(downgrade) or "op.execute" in path.read_text(encoding="utf-8"), (
            f"{path.name} downgrade() must provide rollback operations"
        )


def test_analysis_run_migration_adds_and_rolls_back_isolated_run_tables() -> None:
    migration_path = MIGRATIONS_DIR / "20261201_090000_add_analysis_runs.py"
    migration = ast.parse(migration_path.read_text(encoding="utf-8"), filename=str(migration_path))
    upgrade = ast.unparse(_function_node(migration, "upgrade"))
    downgrade = ast.unparse(_function_node(migration, "downgrade"))
    assert "analysis_runs" in upgrade
    assert "analysis_pages" in upgrade
    assert "uq_analysis_page_run_url" in upgrade
    assert "analysis_pages" in downgrade
    assert "analysis_runs" in downgrade


def test_analysis_signal_migration_adds_and_rolls_back_signal_columns() -> None:
    migration_path = MIGRATIONS_DIR / "20261201_101000_add_analysis_page_signals.py"
    migration = ast.parse(migration_path.read_text(encoding="utf-8"), filename=str(migration_path))
    upgrade = ast.unparse(_function_node(migration, "upgrade"))
    downgrade = ast.unparse(_function_node(migration, "downgrade"))
    for column in ("html_lang", "canonical_url", "meta_robots", "h1_count", "word_count", "persian_script_char_count", "alphabetic_char_count"):
        assert column in upgrade
        assert column in downgrade


def test_migration_rollbacks_cover_tables_columns_and_indexes_created_by_upgrades() -> None:
    for path, module in _migration_modules():
        text = path.read_text(encoding="utf-8")
        upgrade_calls = _called_op_names(_function_node(module, "upgrade"))
        downgrade_calls = _called_op_names(_function_node(module, "downgrade"))

        if "create_table" in upgrade_calls:
            assert "drop_table" in downgrade_calls, f"{path.name} creates tables without rollback drop_table"
        if "add_column" in upgrade_calls:
            assert "drop_column" in downgrade_calls, f"{path.name} adds columns without rollback drop_column"
        if "create_index" in upgrade_calls:
            assert "drop_index" in downgrade_calls, f"{path.name} creates indexes without rollback drop_index"
        if "CREATE TABLE IF NOT EXISTS" in text:
            assert "drop_table" in downgrade_calls, f"{path.name} raw SQL creates tables without rollback drop_table"
        if "CREATE INDEX IF NOT EXISTS" in text:
            assert "DROP INDEX IF EXISTS" in text, f"{path.name} raw SQL creates indexes without rollback DROP INDEX"


def _column_is_present_after_migrations(schema_sql: str, table_name: str, column_name: str) -> bool:
    if f"    {column_name} " in schema_sql or f'    "{column_name}" ' in schema_sql:
        return True
    needle = f'"{table_name}", sa.Column("{column_name}"'
    raw_needle = f"ADD COLUMN IF NOT EXISTS {column_name}"
    return any(needle in path.read_text(encoding="utf-8") or raw_needle in path.read_text(encoding="utf-8") for path in MIGRATIONS_DIR.glob("*.py"))


def test_latest_migration_set_preserves_radar_required_runtime_tables_and_columns() -> None:
    schema_sql = STRUCTURE_SQL.read_text(encoding="utf-8")
    for table in (Source, UrlFrontier, SourceStats):
        assert f"CREATE TABLE public.{table.__tablename__}" in schema_sql
        for column in table.__table__.columns:
            assert _column_is_present_after_migrations(schema_sql, table.__tablename__, column.name), (
                f"{table.__tablename__}.{column.name} missing from structure_only.sql and migrations"
            )

    latest = (MIGRATIONS_DIR / "20260530_120000_split_page_metadata_analytics.py").read_text(encoding="utf-8")
    assert "CREATE TABLE IF NOT EXISTS page_metadata_analytics" in latest
    assert "metadata_id INTEGER NOT NULL UNIQUE REFERENCES page_metadata(id) ON DELETE CASCADE" in latest
    assert "idx_page_metadata_domain_source_hash_text" in latest
    assert "idx_page_metadata_domain_source_near_dup" in latest
    assert "DROP INDEX IF EXISTS {index_name}" in latest


def test_latest_migration_set_preserves_crawler_and_radar_runtime_enums() -> None:
    schema_sql = STRUCTURE_SQL.read_text(encoding="utf-8")
    enum_expectations = {
        "sourcekind": [item.value for item in SourceKind],
        "frontierstatus": [item.value for item in FrontierStatus],
        "taskkind": [item.value for item in TaskKind],
        "errorcategory": [item.value for item in ErrorCategory],
    }
    for enum_name, expected_values in enum_expectations.items():
        enum_block_start = schema_sql.index(f"CREATE TYPE public.{enum_name} AS ENUM")
        enum_block_end = schema_sql.index(");", enum_block_start)
        enum_block = schema_sql[enum_block_start:enum_block_end]
        for value in expected_values:
            assert f"'{value}'" in enum_block, f"{enum_name} missing runtime enum value {value}"
