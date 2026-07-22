"""
loaders.py — بارگذاري فايل‌ها از منابع مختلف
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, Generator, List

from utils.logger import get_logger

logger = get_logger(__name__)


def load_json(path: Path) -> Any:
    """Load and return parsed JSON from *path*."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def iter_csv(
    path: Path,
    delimiter: str = ",",
    skip_header: bool = True,
) -> Generator[List[str], None, None]:
    """
    Iterate over rows of a CSV/TSV file.

    Args:
        path:        File path.
        delimiter:   Field separator (default ``','``).
        skip_header: If True, skip the first row.

    Yields:
        List[str] — one list per row.
    """
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter=delimiter)
        for i, row in enumerate(reader):
            if skip_header and i == 0:
                continue
            yield row


def discover_files(directory: Path, suffixes: tuple[str, ...]) -> List[Path]:
    """
    Return all files under *directory* whose suffix matches *suffixes*.
    Non-existent directories return an empty list (no error).
    """
    if not directory.exists():
        logger.debug(f"Directory does not exist: {directory}")
        return []
    files = [p for p in directory.rglob("*") if p.suffix.lower() in suffixes]
    logger.debug(f"Found {len(files)} file(s) in {directory}")
    return sorted(files)


def safe_load_json(path: Path, default: Any = None) -> Any:
    """Load JSON; return *default* on any error."""
    try:
        return load_json(path)
    except (FileNotFoundError, json.JSONDecodeError, OSError) as exc:
        logger.warning(f"Could not load {path}: {exc}")
        return default
