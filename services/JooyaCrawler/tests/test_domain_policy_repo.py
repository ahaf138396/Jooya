from datetime import datetime, timezone

import pytest

from crawler.storage.postgres import domain_policy_repo


@pytest.mark.anyio
async def test_register_successful_fetch_uses_atomic_upsert_sql():
    class _Conn:
        def __init__(self):
            self.query = None
            self.params = None

        async def execute_query_dict(self, query, params):
            self.query = query
            self.params = params
            return [{"domain": "example.com", "crawled_today": 1}]

    conn = _Conn()
    now = datetime.now(timezone.utc)
    row = await domain_policy_repo.register_successful_fetch(
        conn,
        domain="example.com",
        min_delay_ms=1000,
        daily_limit=100,
        now=now,
    )

    assert row["crawled_today"] == 1
    assert "ON CONFLICT (domain) DO UPDATE" in conn.query
    assert "counter_date" in conn.query
    assert conn.params == ["example.com", 1000, 100, now]
