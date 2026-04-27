import re
from pathlib import Path

from crawler.contracts.radar_enums import ErrorCategory, FrontierStatus, TaskKind


def _load_structure_only_sql() -> str:
    repo_root = Path(__file__).resolve().parents[3]
    schema_path = repo_root / "core" / "configs" / "structure_only.sql"
    assert schema_path.exists(), f"Missing schema file: {schema_path}"
    return schema_path.read_text(encoding="utf-8")


def _extract_enum_values(schema_sql: str, enum_name: str) -> list[str]:
    pattern = rf"CREATE TYPE public\.{enum_name} AS ENUM \((?P<body>.*?)\);"
    match = re.search(pattern, schema_sql, flags=re.DOTALL)
    assert match is not None, f"Enum public.{enum_name} not found in structure_only.sql"
    body = match.group("body")
    return re.findall(r"'([^']+)'", body)


def test_radar_runtime_enums_match_db_schema() -> None:
    schema_sql = _load_structure_only_sql()

    assert _extract_enum_values(schema_sql, "frontierstatus") == [status.value for status in FrontierStatus]
    assert _extract_enum_values(schema_sql, "taskkind") == [kind.value for kind in TaskKind]
    assert _extract_enum_values(schema_sql, "errorcategory") == [category.value for category in ErrorCategory]
