from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from radar.domain.models import AnalysisPage, AnalysisRun
from radar.domain.services import analysis_service as service


@pytest.fixture
def session_factory(tmp_path):
    engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'analysis.db'}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )
    AnalysisRun.__table__.create(engine)
    AnalysisPage.__table__.create(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def make_run(session_factory, *, max_pages=10):
    with session_factory() as session:
        run = AnalysisRun(
            id="run-1",
            original_url="https://example.com",
            normalized_url="https://example.com/",
            root_host="example.com:443",
            max_pages=max_pages,
            result_snapshot={"pages": []},
        )
        session.add(run)
        session.commit()
        return run


def test_normalize_url_canonicalizes_host_and_removes_fragment():
    assert service.normalize_url("HTTPS://Example.COM:443/a#part") == "https://example.com/a"


@pytest.mark.parametrize("url", ["ftp://example.com", "https://user:pass@example.com", "not a url"])
def test_normalize_url_rejects_unsupported_or_ambiguous_values(url):
    with pytest.raises(service.UnsafeURL):
        service.normalize_url(url)


def test_destination_validation_rejects_private_dns_answers():
    answers = [(None, None, None, None, ("10.0.0.8", 443))]
    with pytest.raises(service.UnsafeURL, match="non-public"):
        service.validate_public_destination("https://example.com", resolver=lambda *a, **k: answers)


def test_fetch_rejects_redirect_outside_the_run_scope(monkeypatch):
    class RedirectResponse:
        status_code = 302
        is_redirect = True
        headers = {"location": "http://127.0.0.1/admin"}

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    class FakeClient:
        def __init__(self, **_):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def stream(self, *_args, **_kwargs):
            return RedirectResponse()

    monkeypatch.setattr(service.httpx, "Client", FakeClient)
    monkeypatch.setattr(service, "validate_public_destination", lambda *_args, **_kwargs: None)
    with pytest.raises(service.UnsafeURL, match="left the analysis website scope"):
        service.fetch_page("https://example.com", ("example.com", None))


def test_page_admission_is_atomic_at_ten_under_concurrency(session_factory):
    make_run(session_factory)
    urls = [f"https://example.com/{i}" for i in range(40)]
    with ThreadPoolExecutor(max_workers=16) as pool:
        accepted = list(pool.map(lambda url: service._claim_page("run-1", url, session_factory), urls))
    assert sum(accepted) == 10
    with session_factory() as session:
        run = session.get(AnalysisRun, "run-1")
        pages = session.query(AnalysisPage).filter_by(run_id="run-1").count()
        assert run.attempted_count == 10
        assert pages == 10


def test_page_admission_deduplicates_and_does_not_consume_extra_budget(session_factory):
    make_run(session_factory)
    assert service._claim_page("run-1", "https://example.com/a", session_factory)
    assert not service._claim_page("run-1", "https://example.com/a", session_factory)
    with session_factory() as session:
        assert session.get(AnalysisRun, "run-1").attempted_count == 1


def test_partial_failure_preserves_successful_page_evidence(session_factory):
    make_run(session_factory, max_pages=2)

    def fetch(url, scope):
        if url.endswith("/bad"):
            raise RuntimeError("network unavailable")
        return {
            "url": url,
            "http_status": 200,
            "content_type": "text/html",
            "title": "Jooya",
            "description": "A website",
            "html_lang": "fa",
            "canonical_url": "https://example.com/",
            "meta_robots": None,
            "h1_count": 1,
            "word_count": 5,
            "persian_script_char_count": 20,
            "alphabetic_char_count": 20,
            "headings": ["Welcome"],
            "links": ["https://example.com/bad"],
        }

    with session_factory() as session:
        run = session.get(AnalysisRun, "run-1")
        run.status = "QUEUED"
        session.commit()
    service.run_analysis("run-1", session_factory, page_fetcher=fetch)
    with session_factory() as session:
        run = session.get(AnalysisRun, "run-1")
        assert run.status == "PARTIAL"
        assert (run.attempted_count, run.successful_count, run.failed_count) == (2, 1, 1)
        assert run.result_snapshot["pages"][0]["title"] == "Jooya"
        assert run.result_snapshot["pages"][1]["error"] == "network unavailable"


def test_page_parser_captures_visible_content_and_seo_signals():
    parser = service._PageParser()
    parser.feed(
        '<html lang="fa-IR"><head><title>راهنمای جویا</title>'
        '<meta name="description" content="شرح صفحه">'
        '<meta name="robots" content="noindex">'
        '<link rel="canonical" href="/guide"></head>'
        '<body><h1>راهنما</h1><p>محتوای فارسی</p>'
        '<script>متن پنهان</script><a href="/next">بعدی</a></body></html>'
    )
    assert parser.html_lang == "fa-IR"
    assert parser.title == ["راهنمای جویا"]
    assert parser.description == "شرح صفحه"
    assert parser.meta_robots == "noindex"
    assert parser.canonical_url == "/guide"
    assert parser.h1_count == 1
    assert "متن پنهان" not in " ".join(parser.text_chunks)
    assert parser.links == ["/next"]
