from pathlib import Path


def test_page_metadata_schema_contains_decision_columns() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    schema_path = repo_root / "crawler" / "structure_only1.sql"
    assert schema_path.exists(), f"Missing schema file: {schema_path}"
    schema_sql = schema_path.read_text(encoding="utf-8")

    assert "CREATE TABLE IF NOT EXISTS public.page_metadata" in schema_sql
    assert "content_score integer" in schema_sql
    assert "content_quality character varying(8)" in schema_sql
    assert "unique_word_ratio_norm double precision" in schema_sql
    assert "skip_indexing boolean DEFAULT false NOT NULL" in schema_sql
    assert "near_dup_fingerprint character varying(16)" in schema_sql
    assert "near_dup_score double precision" in schema_sql
    assert "chk_page_metadata_near_dup_fields" in schema_sql
    assert "uq_page_metadata_hash_text_active" in schema_sql


def test_frontier_schema_uses_global_dedupe_and_source_attribution_table() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    schema_path = repo_root / "crawler" / "structure_only1.sql"
    assert schema_path.exists(), f"Missing schema file: {schema_path}"
    schema_sql = schema_path.read_text(encoding="utf-8")

    assert "CONSTRAINT uq_frontier_url_source UNIQUE (url, task_kind)" in schema_sql
    assert "CREATE TABLE IF NOT EXISTS public.frontier_url_sources" in schema_sql
    assert "PRIMARY KEY (frontier_id, source_id)" in schema_sql
