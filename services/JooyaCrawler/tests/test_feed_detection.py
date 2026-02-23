from crawler.parsing.feed_detection import is_feed_url, looks_like_feed


def test_is_feed_url_matches_common_patterns():
    assert is_feed_url("https://example.com/feed")
    assert is_feed_url("https://example.com/rss.xml")
    assert not is_feed_url("https://example.com/about")


def test_looks_like_feed_from_content_type_and_markup():
    rss_body = "<?xml version='1.0'?><rss><channel><title>Feed</title><item>Post</item></channel></rss>"
    assert looks_like_feed(rss_body, "application/rss+xml")

    html_body = "<html><body><p>Hello</p></body></html>"
    assert not looks_like_feed(html_body, "text/html")
