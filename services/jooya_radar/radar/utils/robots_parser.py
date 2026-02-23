"""Robots.txt parsing helpers."""
from __future__ import annotations

import urllib.robotparser
from typing import Optional


class RobotsHelper:
    def __init__(self, robots_txt: str | None) -> None:
        self.parser = urllib.robotparser.RobotFileParser()
        if robots_txt:
            self.parser.parse(robots_txt.splitlines())

    def is_allowed(self, user_agent: str, url: str) -> bool:
        return self.parser.can_fetch(user_agent, url)

    def crawl_delay(self, user_agent: str) -> Optional[int]:
        try:
            delay = self.parser.crawl_delay(user_agent)
            return int(delay) if delay is not None else None
        except Exception:
            return None
