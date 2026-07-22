"""
utils/logger.py — راه‌اندازی سیستم لاگ رنگی
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path


def setup_logging(verbose: bool = False, log_dir: Path | None = None) -> None:
    """
    Configure root logger with:
    - Console handler (colorlog if available, plain otherwise)
    - Optional file handler
    """
    level = logging.DEBUG if verbose else logging.INFO

    handlers: list[logging.Handler] = []

    # ── Console handler ───────────────────────────────────────────────────────
    try:
        import colorlog  # type: ignore

        fmt = colorlog.ColoredFormatter(
            "%(log_color)s%(levelname)-8s%(reset)s %(cyan)s%(name)-20s%(reset)s %(message)s",
            log_colors={
                "DEBUG":    "white",
                "INFO":     "green",
                "WARNING":  "yellow",
                "ERROR":    "red",
                "CRITICAL": "bold_red",
            },
        )
    except ImportError:
        fmt = logging.Formatter("%(levelname)-8s %(name)-20s %(message)s")

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(level)
    ch.setFormatter(fmt)
    handlers.append(ch)

    # ── File handler ──────────────────────────────────────────────────────────
    if log_dir:
        log_dir.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_dir / "build.log", encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)-8s %(name)s: %(message)s",
            datefmt="%H:%M:%S",
        ))
        handlers.append(fh)

    logging.basicConfig(level=logging.DEBUG, handlers=handlers, force=True)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
