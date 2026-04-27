from __future__ import annotations

from enum import Enum


class FrontierStatus(str, Enum):
    PENDING = "PENDING"
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    DONE = "DONE"
    FAILED = "FAILED"
    SKIPPED_ROBOTS = "SKIPPED_ROBOTS"


class TaskKind(str, Enum):
    PAGE = "PAGE"
    SITEMAP_INDEX = "SITEMAP_INDEX"
    SITEMAP_URLSET = "SITEMAP_URLSET"


class ErrorCategory(str, Enum):
    NETWORK = "NETWORK"
    ROBOTS = "ROBOTS"
    TIMEOUT = "TIMEOUT"
    HTTP_ERROR = "HTTP_ERROR"
    DNS = "DNS"
    INVALID_MIME = "INVALID_MIME"
    UNEXPECTED = "UNEXPECTED"
