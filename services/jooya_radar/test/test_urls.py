import pytest

from radar.utils.urls import get_host, normalize_url


def test_normalize_url_strips_fragment_and_joins_base():
    result = normalize_url("/path/page.html#section", base="https://example.com")
    assert result == "https://example.com/path/page.html"


def test_get_host_returns_hostname():
    assert get_host("https://blog.example.com/article") == "blog.example.com"
    assert get_host("invalid") == ""