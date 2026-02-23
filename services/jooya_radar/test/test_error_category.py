from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from radar.domain.models import ErrorCategory, FrontierStatus, UrlFrontier


def test_url_frontier_persists_http_error_category() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE sources (id INTEGER PRIMARY KEY)"))
        connection.execute(text("INSERT INTO sources (id) VALUES (1)"))

    UrlFrontier.__table__.create(bind=engine)

    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    with session_factory() as session:
        entry = UrlFrontier(
            url="https://example.com/failing",
            source_id=1,
            status=FrontierStatus.FAILED,
            error_category=ErrorCategory.HTTP_ERROR,
        )
        session.add(entry)
        session.commit()

        reloaded = session.get(UrlFrontier, entry.id)

    assert reloaded is not None
    assert reloaded.error_category == ErrorCategory.HTTP_ERROR
