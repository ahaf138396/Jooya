"""Export Jooya Radar OpenAPI contract to a versioned JSON file."""
from __future__ import annotations

import json
from pathlib import Path

from radar.main import create_app


def main() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    output_path = repo_root / "contracts" / "api" / "v1" / "openapi.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    app = create_app()
    schema = app.openapi()
    output_path.write_text(
        json.dumps(schema, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"OpenAPI contract exported to {output_path}")


if __name__ == "__main__":
    main()
