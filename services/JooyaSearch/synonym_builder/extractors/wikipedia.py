"""
extractors/wikipedia.py — استخراج از ويکي‌پدياي فارسي
========================================================
صفحات redirect ويکي‌پديا اغلب مترادف‌هاي يک مفهوم هستند.

استراتژي:
  1. جستجو در دسته‌بندي‌هاي مشخص (مثلاً «رايانه»)
  2. دريافت صفحات redirect که به يک مقاله اصلي اشاره دارند
  3. عنوان صفحه اصلي + عنوان‌هاي redirect = گروه مترادف

نياز به اتصال اينترنت دارد؛ اگر اتصال نباشد با خطا رد مي‌شود.
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional

import requests

from config import WIKIPEDIA_API, WIKIPEDIA_DELAY, WIKIPEDIA_MAX_PAGES, REQUEST_TIMEOUT
from extractors import BaseExtractor
from models import SynonymGroup
from normalize import normalize_word
from utils.logger import get_logger

logger = get_logger(__name__)

# Default seed pages to collect redirects for
DEFAULT_SEEDS = [
    # فناوری
    "رایانه", "نرم‌افزار", "اینترنت", "شبکه رایانه‌ای", "هوش مصنوعی",
    "برنامه‌نویسی", "پایگاه داده", "رابط کاربری", "سخت‌افزار",
    # علوم
    "فیزیک", "شیمی", "زیست‌شناسی", "ریاضیات", "نجوم",
    # جغرافیا / اجتماع
    "اقتصاد", "سیاست", "فرهنگ", "هنر", "موسیقی",
    # طبیعت
    "گیاه", "جانور", "اقلیم",
]


def _api_get(params: dict) -> Optional[dict]:
    """Make a GET request to the Wikipedia API; return JSON or None."""
    try:
        resp = requests.get(
            WIKIPEDIA_API,
            params={**params, "format": "json", "utf8": 1},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        logger.debug(f"[Wikipedia] API error: {e}")
        return None


def _get_redirects(title: str) -> List[str]:
    """Return all redirect page titles that point to *title*."""
    redirects: List[str] = []
    params = {
        "action":    "query",
        "titles":    title,
        "prop":      "redirects",
        "rdlimit":   "max",
        "rdnamespace": "0",
    }
    data = _api_get(params)
    if not data:
        return []
    pages = data.get("query", {}).get("pages", {})
    for page in pages.values():
        for rd in page.get("redirects", []):
            t = rd.get("title", "").strip()
            if t:
                redirects.append(t)
    return redirects


def _resolve_redirect(title: str) -> Optional[str]:
    """If *title* is a redirect, return the target page title."""
    params = {
        "action":   "query",
        "titles":   title,
        "redirects": 1,
    }
    data = _api_get(params)
    if not data:
        return None
    redirects = data.get("query", {}).get("redirects", [])
    if redirects:
        return redirects[-1].get("to")
    return title


class WikipediaExtractor(BaseExtractor):
    """
    Builds synonym groups from Wikipedia redirect clusters.

    A cluster = {page title} ∪ {titles of pages that redirect to it}.
    """

    source_name = "wikipedia"
    priority    = 3

    def __init__(self, seeds: Optional[List[str]] = None) -> None:
        self.seeds = seeds or DEFAULT_SEEDS

    def extract(self) -> List[SynonymGroup]:
        all_groups: List[SynonymGroup] = []
        seen_titles: Dict[str, bool] = {}    # resolved target → processed?
        processed   = 0

        for seed in self.seeds:
            if processed >= WIKIPEDIA_MAX_PAGES:
                break

            # Resolve seed to its canonical target
            resolved = _resolve_redirect(seed)
            if not resolved:
                continue
            if resolved in seen_titles:
                continue
            seen_titles[resolved] = True

            # Get redirects
            redirects = _get_redirects(resolved)
            time.sleep(WIKIPEDIA_DELAY)

            if not redirects:
                continue

            # Build synonym group: canonical title + redirect titles
            all_words = [resolved] + redirects
            normalised = [normalize_word(t) for t in all_words]
            normalised = list(dict.fromkeys(w for w in normalised if w))

            if len(normalised) >= 2:
                grp = self._make_group(normalised)
                all_groups.append(grp)
                logger.debug(
                    f"[Wikipedia] '{resolved}' + {len(redirects)} redirects"
                )

            processed += 1

        logger.info(f"[Wikipedia] مجموع: {len(all_groups)} گروه از {processed} صفحه")
        return all_groups
