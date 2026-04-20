from __future__ import annotations

from datetime import datetime
from typing import Any

_ATOMIC_DOMAIN_POLICY_UPDATE_SQL = """
WITH upserted AS (
    INSERT INTO domain_crawl_policy (
        domain,
        min_delay_ms,
        daily_limit,
        crawled_today,
        counter_date,
        last_crawled_at,
        next_allowed_at
    )
    VALUES ($1, $2, $3, 0, CURRENT_DATE, $4, $4)
    ON CONFLICT (domain) DO UPDATE
    SET
        min_delay_ms = EXCLUDED.min_delay_ms,
        daily_limit = EXCLUDED.daily_limit,
        counter_date = CASE
            WHEN domain_crawl_policy.counter_date < CURRENT_DATE THEN CURRENT_DATE
            ELSE domain_crawl_policy.counter_date
        END,
        crawled_today = CASE
            WHEN domain_crawl_policy.counter_date < CURRENT_DATE THEN 1
            ELSE domain_crawl_policy.crawled_today + 1
        END,
        last_crawled_at = EXCLUDED.last_crawled_at,
        next_allowed_at = CASE
            WHEN (
                CASE
                    WHEN domain_crawl_policy.counter_date < CURRENT_DATE THEN 1
                    ELSE domain_crawl_policy.crawled_today + 1
                END
            ) >= GREATEST(EXCLUDED.daily_limit, 0) THEN GREATEST(
                EXCLUDED.last_crawled_at + (GREATEST(EXCLUDED.min_delay_ms, 0) * INTERVAL '1 millisecond'),
                date_trunc('day', EXCLUDED.last_crawled_at + INTERVAL '1 day')
            )
            ELSE EXCLUDED.last_crawled_at + (GREATEST(EXCLUDED.min_delay_ms, 0) * INTERVAL '1 millisecond')
        END
    RETURNING domain, min_delay_ms, daily_limit, crawled_today, counter_date, last_crawled_at, next_allowed_at
)
UPDATE domain_crawl_policy AS policy
SET
    counter_date = CURRENT_DATE,
    crawled_today = CASE
        WHEN policy.counter_date < CURRENT_DATE THEN 1
        ELSE policy.crawled_today
    END,
    last_crawled_at = $4,
    next_allowed_at = CASE
        WHEN (
            CASE
                WHEN policy.counter_date < CURRENT_DATE THEN 1
                ELSE policy.crawled_today
            END
        ) >= GREATEST(policy.daily_limit, 0) THEN GREATEST(
            $4 + (GREATEST(policy.min_delay_ms, 0) * INTERVAL '1 millisecond'),
            date_trunc('day', $4 + INTERVAL '1 day')
        )
        ELSE $4 + (GREATEST(policy.min_delay_ms, 0) * INTERVAL '1 millisecond')
    END
WHERE policy.domain = $1
RETURNING domain, min_delay_ms, daily_limit, crawled_today, counter_date, last_crawled_at, next_allowed_at
""".strip()


async def register_successful_fetch(
    conn: Any,
    *,
    domain: str,
    min_delay_ms: int,
    daily_limit: int,
    now: datetime,
) -> dict[str, Any]:
    rows = await conn.execute_query_dict(
        _ATOMIC_DOMAIN_POLICY_UPDATE_SQL,
        [domain, min_delay_ms, daily_limit, now],
    )
    if not rows:
        raise RuntimeError(f"Failed to update crawl policy for domain={domain}")
    return rows[0]
