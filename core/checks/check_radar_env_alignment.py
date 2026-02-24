#!/usr/bin/env python3
"""Check Radar docker-compose env keys against config aliases."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
COMPOSE_FILE = REPO_ROOT / "core" / "docker-compose.yml"
CONFIG_FILE = REPO_ROOT / "services" / "jooya_radar" / "radar" / "config.py"

ALLOWED_EXTRA_COMPOSE_ENV = {"LOG_LEVEL"}
REQUIRED_RADAR_ALIASES = {"APP_HOST", "APP_PORT", "DATABASE_URL", "RADAR_DATABASE_URL"}


def _extract_radar_compose_env_keys(compose_text: str) -> set[str]:
    lines = compose_text.splitlines()

    in_radar = False
    in_env = False
    radar_indent = 0
    env_indent = 0
    env_keys: set[str] = set()

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        indent = len(line) - len(line.lstrip(" "))

        if not in_radar and re.match(r"\s*radar:\s*$", line):
            in_radar = True
            radar_indent = indent
            continue

        if in_radar and indent <= radar_indent and not re.match(r"\s*radar:\s*$", line):
            break

        if in_radar and not in_env and re.match(r"\s*environment:\s*$", line):
            in_env = True
            env_indent = indent
            continue

        if in_env:
            if indent <= env_indent:
                break
            key_match = re.match(r"\s*([A-Z0-9_]+)\s*:", line)
            if key_match:
                env_keys.add(key_match.group(1))

    return env_keys


def _extract_config_aliases(config_text: str) -> set[str]:
    return set(re.findall(r'alias="([A-Z0-9_]+)"', config_text))


def main() -> int:
    compose_keys = _extract_radar_compose_env_keys(COMPOSE_FILE.read_text(encoding="utf-8"))
    config_aliases = _extract_config_aliases(CONFIG_FILE.read_text(encoding="utf-8"))

    missing_in_compose = sorted(alias for alias in REQUIRED_RADAR_ALIASES if alias in config_aliases and alias not in compose_keys)
    unknown_in_compose = sorted(
        key for key in compose_keys if key not in config_aliases and key not in ALLOWED_EXTRA_COMPOSE_ENV
    )

    if not missing_in_compose and not unknown_in_compose:
        print("✅ Radar env alignment check passed.")
        return 0

    print("❌ Radar env alignment check failed.")
    if missing_in_compose:
        print("Missing in compose (defined as config aliases):")
        for key in missing_in_compose:
            print(f"  - {key}")

    if unknown_in_compose:
        print("Unknown in compose (not found in config aliases):")
        for key in unknown_in_compose:
            print(f"  - {key}")

    return 1


if __name__ == "__main__":
    sys.exit(main())
