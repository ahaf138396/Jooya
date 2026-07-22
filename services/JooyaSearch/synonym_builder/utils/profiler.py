"""
utils/profiler.py — اندازه‌گيري زمان هر مرحله
"""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Dict, Generator


class Profiler:
    """
    Simple context-manager based profiler.

    Usage::

        profiler = Profiler()

        with profiler.measure("farsnet"):
            ...   # code to time

        print(profiler.get_summary())
    """

    def __init__(self) -> None:
        self._times: Dict[str, float] = {}

    @contextmanager
    def measure(self, label: str) -> Generator[None, None, None]:
        start = time.perf_counter()
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            self._times[label] = self._times.get(label, 0.0) + elapsed

    def get_summary(self) -> Dict[str, str]:
        return {label: f"{secs:.3f}s" for label, secs in self._times.items()}

    def total(self) -> float:
        return sum(self._times.values())

    def report(self) -> str:
        lines = [f"  {label:20s}: {secs:.3f}s" for label, secs in self._times.items()]
        lines.append(f"  {'TOTAL':20s}: {self.total():.3f}s")
        return "\n".join(lines)
