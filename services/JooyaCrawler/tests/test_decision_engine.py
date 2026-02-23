from crawler.decisions.decision_engine import make_page_decision


def test_make_page_decision_returns_high_for_article_with_strong_quality_signals():
    decision = make_page_decision(
        features={
            "word_count": 1200,
            "longest_block": 700,
            "link_density": 0.08,
            "unique_word_ratio": 0.82,
            "repetition_penalty": 0.05,
            "ul_count": 1,
            "li_link_ratio": 0.05,
            "persian_char_ratio": 0.55,
            "meta_desc_length": 130,
            "page_kind": "article",
        }
    )

    assert decision["decision_version"] == "decision:v3"
    assert decision["content_quality"] == "MEDIUM"
    assert decision["skip_indexing"] is False


def test_make_page_decision_returns_medium_for_borderline_article():
    decision = make_page_decision(
        features={
            "word_count": 350,
            "longest_block": 280,
            "link_density": 0.33,
            "unique_word_ratio": 0.55,
            "repetition_penalty": 0.15,
            "ul_count": 2,
            "li_link_ratio": 0.35,
            "persian_char_ratio": 0.2,
            "meta_desc_length": 60,
            "page_kind": "article",
        }
    )

    assert decision["content_quality"] == "MEDIUM"
    assert decision["skip_indexing"] is False


def test_make_page_decision_for_feed_is_low_and_skipped():
    decision = make_page_decision(
        features={
            "word_count": 600,
            "longest_block": 260,
            "link_density": 0.25,
            "unique_word_ratio": 0.6,
            "repetition_penalty": 0.15,
            "ul_count": 5,
            "li_link_ratio": 0.75,
            "persian_char_ratio": 0.4,
            "meta_desc_length": 90,
            "page_kind": "feed",
        }
    )

    assert decision["content_quality"] == "LOW"
    assert decision["skip_indexing"] is True
    assert decision["is_feed_or_category"] is True
