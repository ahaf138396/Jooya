import pytest

from crawler.parsing.domain_profiles import DomainPruneProfile
from crawler.parsing.html_extractor import (
    ParserDomainContext,
    extract_title,
    extract_text,
    extract_links,
    process_page_sync,
)


def test_extract_title_handles_missing_and_whitespace():
    html = "<html><head><title>  Sample Page  </title></head><body></body></html>"
    assert extract_title(html) == "Sample Page"

    html_no_title = "<html><head></head><body></body></html>"
    assert extract_title(html_no_title) == ""


def test_extract_text_prefers_main_blocks():
    html = (
        "<html><body>"
        "<nav><ul><li><a href='/home'>Home</a></li></ul></nav>"
        "<article><h1>Heading</h1><p>Hello world! This is a longer main content sentence.</p></article>"
        "<section><div>Another paragraph here.</div></section>"
        "</body></html>"
    )

    text = extract_text(html)
    assert "longer main content sentence" in text
    assert "Home" not in text


def test_extract_text_downranks_link_heavy_blocks():
    html = (
        "<html><body>"
        "<div><a href='/a'>A</a><a href='/b'>B</a><a href='/c'>C</a></div>"
        "<div><h2>Story</h2><p>This is the main story content with enough words.</p></div>"
        "</body></html>"
    )

    text = extract_text(html)
    assert "main story content" in text


@pytest.mark.parametrize(
    "href,expected",
    [
        ("/about", "https://example.com/about"),
        ("../relative", "https://example.com/relative"),
        ("javascript:void(0)", None),
    ],
)
def test_extract_links_normalizes_and_skips_js(href, expected):
    html = f"<html><body><a href='{href}'>Link</a></body></html>"
    links = extract_links("https://example.com/base/", html)

    assert isinstance(links, list)
    assert all(isinstance(link, str) for link in links)

    if expected is None:
        assert links == []
    else:
        assert links == [expected]


def test_process_page_sync_applies_domain_profile_before_general_prune():
    html = (
        "<html><body>"
        "<article>"
        "<p>متن اصلی صفحه با جزئیات کافی برای استخراج.</p>"
        "<div id='sidebar'><p>باکس کناری تبلیغاتی</p></div>"
        "</article>"
        "</body></html>"
    )

    with_profile = process_page_sync(
        html=html,
        base_url="https://example.com/story",
        domain_profile=DomainPruneProfile(id_selectors=("#sidebar",)),
    )
    without_profile = process_page_sync(html=html, base_url="https://example.com/story")

    assert "باکس کناری" not in with_profile.text
    assert "باکس کناری" in without_profile.text


def test_process_page_sync_filters_repeated_domain_fingerprints():
    repeated = " ".join(["this repeated sidebar block should be filtered" for _ in range(8)])
    main = "This is the unique main article body with enough detail and punctuation to keep."
    html = (
        "<html><body>"
        f"<div>{repeated}</div>"
        f"<article><p>{main}</p></article>"
        "</body></html>"
    )
    warmup = process_page_sync(html=html, base_url="https://example.com/a")
    repeated_fp = max(warmup.block_fingerprints, key=warmup.block_fingerprints.get)

    context = ParserDomainContext(
        frequent_fingerprints=frozenset({repeated_fp}),
        min_text_length=80,
        repeat_threshold=3,
    )
    filtered = process_page_sync(
        html=html,
        base_url="https://example.com/b",
        domain_context=context,
    )

    assert "repeated sidebar block" not in filtered.text
    assert "unique main article body" in filtered.text
