from scripts.mongo_index_audit import (
    choose_duplicate_drops,
    choose_quality_index_drops,
    find_canonical_url_index,
)


def test_choose_duplicate_drops_finds_exact_duplicates():
    indexes = {
        "_id_": {"key": [("_id", 1)]},
        "status_code_1_created_at_-1": {
            "key": [("status_code", 1), ("created_at", -1)],
            "background": True,
        },
        "status_created_dup": {
            "key": [("status_code", 1), ("created_at", -1)],
            "background": True,
        },
    }

    drops = choose_duplicate_drops(indexes)

    assert len(drops) == 1
    assert drops[0].name == "status_created_dup"


def test_choose_quality_index_drops_prefers_descending_index():
    indexes = {
        "quality_confidence_1": {"key": [("quality.quality_confidence", 1)]},
        "quality_confidence_-1": {"key": [("quality.quality_confidence", -1)]},
    }

    drops = choose_quality_index_drops(indexes)

    assert len(drops) == 1
    assert drops[0].name == "quality_confidence_1"


def test_find_canonical_url_index_modes():
    indexes = {
        "url_1": {
            "key": [("url", 1)],
            "unique": True,
        },
        "url_1_fetched_at_-1_unique": {
            "key": [("url", 1), ("fetched_at", -1)],
            "unique": True,
        },
    }

    assert find_canonical_url_index(indexes, with_history=False) == "url_1"
    assert find_canonical_url_index(indexes, with_history=True) == "url_1_fetched_at_-1_unique"
