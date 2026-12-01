from copy import deepcopy

from radar.domain.services.scoring_service import score_snapshot


def page(**updates):
    value = {
        "url": "https://example.com/",
        "final_url": "https://example.com/",
        "status": "COMPLETED",
        "title": "راهنمای جویا برای شروع کار",
        "description": "راهنمای فارسی برای استفاده از جویا و خدمات وب.",
        "html_lang": "fa",
        "canonical_url": "https://example.com/",
        "meta_robots": None,
        "h1_count": 1,
        "word_count": 10,
        "persian_script_char_count": 36,
        "alphabetic_char_count": 40,
        "headings": ["راهنمای جویا"],
        "links": ["https://example.com/about"],
    }
    value.update(updates)
    return value


def test_scoring_is_deterministic_and_explains_page_evidence():
    pages = [page()]
    first = score_snapshot(deepcopy(pages), root_url="https://example.com/", attempted_count=1)
    second = score_snapshot(deepcopy(pages), root_url="https://example.com/", attempted_count=1)
    assert first == second
    assert first["scoring_version"] == "rules-v1"
    assert first["scores"]["overall"] == 100.0
    assert first["scores"]["categories"]["seo_basics"]["score"] == 100.0
    assert first["coverage"]["page_coverage_percent"] == 100.0
    assert pages[0].get("internal_link_count") is None


def test_failed_pages_reduce_coverage_without_becoming_zero_score_pages():
    pages = [page(), page(url="https://example.com/broken", status="FAILED", title=None, links=[], word_count=0)]
    result = score_snapshot(pages, root_url="https://example.com/", attempted_count=2)
    assert result["scores"]["overall"] == 100.0
    assert result["coverage"]["pages_analyzed"] == 1
    assert result["coverage"]["pages_attempted"] == 2
    assert result["coverage"]["page_coverage_percent"] == 50.0
    assert result["coverage"]["rule_checks_possible"] == 12
    assert result["coverage"]["rule_checks_evaluated"] == 6


def test_seo_persian_and_link_findings_include_evidence_and_recommendations():
    result = score_snapshot(
        [page(title="", description=None, h1_count=0, persian_script_char_count=0,
              links=["https://external.example/path"], meta_robots="noindex, nofollow")],
        root_url="https://example.com/",
        attempted_count=1,
    )
    codes = {finding["code"] for finding in result["findings"]}
    assert {"SEO_TITLE_MISSING", "SEO_DESCRIPTION_MISSING", "SEO_H1_COUNT", "CONTENT_PERSIAN_SCRIPT_LOW",
            "LINKS_NO_INTERNAL_LINKS", "SEO_NOINDEX_PRESENT"} <= codes
    for finding in result["findings"]:
        assert finding["url"] == "https://example.com/"
        assert finding["recommendation"]
        assert isinstance(finding["evidence"], dict)


def test_unknown_persian_signal_has_no_category_score():
    result = score_snapshot(
        [page(word_count=0, alphabetic_char_count=0, persian_script_char_count=0)],
        root_url="https://example.com/",
        attempted_count=1,
    )
    assert result["scores"]["categories"]["persian_script"]["score"] is None
    assert result["coverage"]["rule_checks_evaluated"] == 5
    assert result["coverage"]["rule_coverage_percent"] == round(500 / 6, 1)


def test_internal_link_graph_reports_pages_without_inbound_links():
    root = page(links=["https://example.com/about"])
    about = page(url="https://example.com/about", final_url="https://example.com/about", links=[])
    orphan = page(url="https://example.com/orphan", final_url="https://example.com/orphan", links=[])
    result = score_snapshot([root, about, orphan], root_url="https://example.com/", attempted_count=3)
    findings = {(item["code"], item["url"]) for item in result["findings"]}
    assert ("LINKS_NO_INBOUND_INTERNAL_LINKS", "https://example.com/orphan") in findings
    assert ("LINKS_NO_INBOUND_INTERNAL_LINKS", "https://example.com/about") not in findings
    assert about["inbound_internal_link_count"] == 1
    assert orphan["inbound_internal_link_count"] == 0


def test_malformed_links_do_not_abort_scoring():
    result = score_snapshot(
        [page(links=["https://example.com:not-a-port/path"], canonical_url="https://example.com:not-a-port/path")],
        root_url="https://example.com/",
        attempted_count=1,
    )
    assert result["scores"]["overall"] is not None
