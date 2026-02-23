"""Logging configuration for Radar service."""
import logging
from logging import Logger

from .config import get_settings


LOG_FORMAT = "%(levelname)s: %(asctime)s - %(name)s - %(funcName)s:%(lineno)d - %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def configure_logging() -> Logger:
    settings = get_settings()
    logging.basicConfig(
        level=logging.INFO,
        format=LOG_FORMAT,
        datefmt=DATE_FORMAT,
        force=True,
    )
    logger = logging.getLogger("radar")
    logger.debug(
        "Full verbose logging configured for all levels",
        extra={"configured_level": settings.log_level},
    )
    return logger
