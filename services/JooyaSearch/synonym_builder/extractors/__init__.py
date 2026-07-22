"""
extractors — استخراج‌کننده‌هاي منابع مختلف
===========================================
هر استخراج‌کننده از BaseExtractor ارث مي‌برد
و متد extract() را پياده‌سازي مي‌کند.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from models import SynonymGroup


class BaseExtractor(ABC):
    """Abstract base class for all synonym extractors."""

    # Subclasses must set these
    source_name: str = "unknown"
    priority:    int = 1

    @abstractmethod
    def extract(self) -> List[SynonymGroup]:
        """
        Extract synonym groups from the source.

        Returns:
            List of SynonymGroup objects.
        """
        ...

    def _make_group(self, words: list[str], **kwargs) -> SynonymGroup:
        """Convenience factory that attaches source/priority automatically."""
        return SynonymGroup(
            words   = set(words),
            sources = {self.source_name},
            priority = self.priority,
            **kwargs,
        )
