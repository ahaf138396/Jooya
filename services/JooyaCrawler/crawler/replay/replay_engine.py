# crawler/replay/replay_engine.py

from crawler.decisions.decision_engine import make_page_decision
from crawler.storage.mongo_storage_manager import MongoStorageManager
from crawler.models.page_decision_model import PageDecision
from crawler.models.page_model import CrawledPage
from tortoise.transactions import in_transaction


async def replay_decisions(
    *,
    decision_version: str,
    batch_size: int = 500
) -> None:
    mongo = MongoStorageManager()
    offset = 0

    while True:
        pages = await CrawledPage.all().offset(offset).limit(batch_size)
        if not pages:
            break

        for page in pages:
            features = await mongo.get_features(page.id)
            if not features:
                continue

            decision = make_page_decision(features=features)
            decision["decision_version"] = decision_version

            async with in_transaction() as conn:
                await PageDecision.get_or_create(
                    page=page,
                    decision_version=decision_version,
                    defaults=decision,
                    using_db=conn
                )

        offset += batch_size
