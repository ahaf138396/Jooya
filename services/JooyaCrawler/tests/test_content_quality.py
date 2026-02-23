from crawler.parsing.legacy_content_quality import evaluate_content_quality


def test_content_quality_scores_high_with_dense_text():
    long_block = " ".join(["meaningful content" for _ in range(120)])
    html = f"<html><body><article><p>{long_block}</p><a href='/ref'>Ref</a></article></body></html>"

    metrics = evaluate_content_quality(
        text=long_block,
        html_length=len(html),
        link_density=0.05,
        url="https://example.com/post",
    )

    assert metrics["content_quality"] == "HIGH"
    assert metrics["content_score"] >= 70
    assert metrics["longest_block"] >= 300
    assert metrics["link_density"] < 0.15


def test_content_quality_flags_blacklisted_urls_as_low():
    text = " ".join(["news" for _ in range(400)])
    html = f"<html><body><div>{text}</div></body></html>"

    metrics = evaluate_content_quality(
        text=text,
        html_length=len(html),
        link_density=0.45,
        url="https://example.com/rss/feed",
    )

    assert metrics["is_feed_or_category"] is True
    assert metrics["content_quality"] == "LOW"


def test_content_quality_handles_link_heavy_text():
    text = "short text" * 40

    metrics = evaluate_content_quality(
        text=text,
        html_length=500,
        link_density=0.5,
        url="https://example.com/page",
    )

    assert metrics["link_density"] > 0.3
    assert metrics["content_quality"] == "LOW"
