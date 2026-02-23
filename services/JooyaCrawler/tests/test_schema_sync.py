from pathlib import Path


def test_page_metadata_schema_contains_decision_columns() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    schema_path = repo_root / "crawler" / "structure_only1.sql"
    assert schema_path.exists(), f"Missing schema file: {schema_path}"
    schema_sql = schema_path.read_text(encoding="utf-8")

    assert "CREATE TABLE public.page_metadata" in schema_sql
    assert "content_score integer" in schema_sql
    assert "content_quality character varying(8)" in schema_sql
    assert "unique_word_ratio_norm double precision" in schema_sql
    assert "skip_indexing boolean DEFAULT false NOT NULL" in schema_sql
