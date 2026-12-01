"""Deterministic exhibition findings and scores from stored page evidence."""
from __future__ import annotations

from radar.domain.services.analysis_service import UnsafeURL, _is_in_scope, normalize_url, site_scope

SCORING_VERSION = "rules-v1"
CATEGORY_WEIGHTS = {"seo_basics": 0.6, "persian_script": 0.2, "internal_links": 0.2}
SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _finding(code: str, severity: str, title: str, recommendation: str, url: str, evidence: dict) -> dict:
    return {
        "code": code,
        "severity": severity,
        "title": title,
        "recommendation": recommendation,
        "url": url,
        "evidence": evidence,
    }


def score_snapshot(pages: list[dict], *, root_url: str, attempted_count: int) -> dict:
    """Score only observable evidence; failed pages reduce coverage, not scores."""
    successful = [page for page in pages if page.get("status") == "COMPLETED"]
    scope = site_scope(root_url)

    def internal_target(value: str) -> str | None:
        try:
            normalized = normalize_url(value)
            return normalized if _is_in_scope(normalized, scope) else None
        except (UnsafeURL, ValueError):
            return None

    inbound_counts: dict[str, int] = {}
    for source_page in successful:
        for target in source_page.get("links", []):
            normalized_target = internal_target(target)
            if normalized_target:
                inbound_counts[normalized_target] = inbound_counts.get(normalized_target, 0) + 1
    findings: list[dict] = []
    seo_checks: list[bool] = []
    persian_checks: list[bool] = []
    link_checks: list[bool] = []
    evaluated_checks = 0

    for page in successful:
        url = page["url"]
        title = (page.get("title") or "").strip()
        description = (page.get("description") or "").strip()
        h1_count = int(page.get("h1_count") or 0)
        title_present = bool(title)
        title_in_range = 10 <= len(title) <= 60
        description_present = bool(description)
        one_h1 = h1_count == 1
        seo_checks.extend((title_present, title_in_range, description_present, one_h1))
        evaluated_checks += 4

        if not title_present:
            findings.append(_finding(
                "SEO_TITLE_MISSING", "high", "Page title is missing",
                "Add a concise, page-specific title between 10 and 60 characters.", url,
                {"title": page.get("title")},
            ))
        elif not title_in_range:
            findings.append(_finding(
                "SEO_TITLE_LENGTH", "medium", "Page title length is outside the guidance range",
                "Review the title and keep it between 10 and 60 characters.", url,
                {"title": title, "character_count": len(title), "recommended_min": 10, "recommended_max": 60},
            ))
        if not description_present:
            findings.append(_finding(
                "SEO_DESCRIPTION_MISSING", "medium", "Meta description is missing",
                "Add a short, page-specific meta description.", url,
                {"description": page.get("description")},
            ))
        if not one_h1:
            findings.append(_finding(
                "SEO_H1_COUNT", "medium" if h1_count == 0 else "low", "Page should have one primary heading",
                "Use one clear H1 heading that describes the page.", url,
                {"h1_count": h1_count, "headings": page.get("headings", [])},
            ))

        robots = (page.get("meta_robots") or "").lower().replace(" ", "")
        if "noindex" in robots:
            findings.append(_finding(
                "SEO_NOINDEX_PRESENT", "info", "Page declares noindex",
                "Confirm that excluding this page from search indexing is intentional.", url,
                {"meta_robots": page.get("meta_robots")},
            ))

        word_count = int(page.get("word_count") or 0)
        alphabetic_count = int(page.get("alphabetic_char_count") or 0)
        persian_count = int(page.get("persian_script_char_count") or 0)
        if word_count > 0 and alphabetic_count > 0:
            persian_ratio = persian_count / alphabetic_count
            detected = persian_ratio >= 0.08
            persian_checks.append(detected)
            if not detected:
                findings.append(_finding(
                    "CONTENT_PERSIAN_SCRIPT_LOW", "info", "Little Persian or Arabic script was detected",
                    "If this page targets Persian readers, review the extracted language and content.", url,
                    {"persian_script_char_count": persian_count, "alphabetic_char_count": alphabetic_count,
                     "ratio": round(persian_ratio, 4), "threshold": 0.08},
                ))

        internal_links = [target for link in page.get("links", []) if (target := internal_target(link))]
        link_checks.append(bool(internal_links))
        if not internal_links:
            findings.append(_finding(
                "LINKS_NO_INTERNAL_LINKS", "low", "No internal links were found on this page",
                "Add relevant links to other pages on the same website where they help visitors navigate.", url,
                {"internal_link_count": 0},
            ))
        page["internal_link_count"] = len(internal_links)
        page_key = internal_target(page.get("final_url") or url) or url
        page["inbound_internal_link_count"] = inbound_counts.get(page_key, 0)
        if url != root_url and len(successful) > 1:
            if page["inbound_internal_link_count"] == 0:
                findings.append(_finding(
                    "LINKS_NO_INBOUND_INTERNAL_LINKS", "low", "No crawled page links to this page",
                    "Add a relevant internal link from another page if this page should be easy to discover.", url,
                    {"inbound_internal_link_count": 0},
                ))
        canonical = page.get("canonical_url")
        if canonical and not internal_target(canonical):
            findings.append(_finding(
                "SEO_CANONICAL_OUT_OF_SCOPE", "medium", "Canonical URL points outside this website",
                "Confirm the canonical target is intentional and points to the preferred page.", url,
                {"canonical_url": canonical},
            ))

    def category(checks: list[bool], weight: float, possible: int | None = None) -> dict:
        if not checks:
            return {"score": None, "weight": weight, "passed": 0, "evaluated": 0}
        return {
            "score": round(100 * sum(checks) / len(checks), 1),
            "weight": weight,
            "passed": sum(checks),
            "evaluated": len(checks),
        }

    categories = {
        "seo_basics": category(seo_checks, CATEGORY_WEIGHTS["seo_basics"]),
        "persian_script": category(persian_checks, CATEGORY_WEIGHTS["persian_script"]),
        "internal_links": category(link_checks, CATEGORY_WEIGHTS["internal_links"]),
    }
    available_weight = sum(item["weight"] for item in categories.values() if item["score"] is not None)
    overall_score = None
    if available_weight:
        overall_score = round(
            sum(item["score"] * item["weight"] for item in categories.values() if item["score"] is not None)
            / available_weight,
            1,
        )

    successful_count = len(successful)
    possible_checks = max(0, attempted_count) * 6
    evaluated_checks += len(persian_checks) + len(link_checks)
    coverage = {
        "pages_attempted": attempted_count,
        "pages_analyzed": successful_count,
        "page_coverage_percent": round(100 * successful_count / attempted_count, 1) if attempted_count else None,
        "rule_checks_evaluated": evaluated_checks,
        "rule_checks_possible": possible_checks,
        "rule_coverage_percent": round(100 * evaluated_checks / possible_checks, 1) if possible_checks else None,
    }
    findings.sort(key=lambda item: (SEVERITY_ORDER[item["severity"]], item["code"], item["url"]))
    return {
        "scoring_version": SCORING_VERSION,
        "scores": {
            "overall": overall_score,
            "categories": categories,
            "method": {
                "aggregation": "passed evaluated checks divided by evaluated checks; category scores use the configured weights, renormalized over available categories",
                "overall_category_weights": CATEGORY_WEIGHTS,
                "seo_rules": {
                    "title_present": True,
                    "title_characters_inclusive": [10, 60],
                    "meta_description_present": True,
                    "h1_count": 1,
                },
                "persian_script_ratio_minimum": 0.08,
                "internal_link_rule": "at least one same-scope link from each successful page",
            },
        },
        "coverage": coverage,
        "findings": findings,
    }
