from radar.utils.robots_parser import RobotsHelper


ROBOTS_TXT = """
User-agent: *
Disallow: /private
Crawl-delay: 5
"""


def test_robots_helper_respects_disallow_and_allows_others():
    helper = RobotsHelper(ROBOTS_TXT)
    assert helper.is_allowed("TestBot", "https://example.com/public")
    assert not helper.is_allowed("TestBot", "https://example.com/private/data")


def test_robots_helper_parses_crawl_delay():
    helper = RobotsHelper(ROBOTS_TXT)
    assert helper.crawl_delay("TestBot") == 5


def test_robots_helper_handles_missing_text():
    helper = RobotsHelper(None)
    assert helper.is_allowed("TestBot", "https://example.com/anything") is False
    assert helper.crawl_delay("TestBot") is None