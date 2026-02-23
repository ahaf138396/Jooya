import pytest

from crawler.storage.models.outbound_link_model import OutboundLink


@pytest.mark.anyio
async def test_bulk_insert_links_keeps_anchor_text(monkeypatch):
    captured = {}

    async def fake_bulk_create(instances, **kwargs):
        captured["instances"] = instances
        captured["kwargs"] = kwargs

    monkeypatch.setattr(OutboundLink, "bulk_create", fake_bulk_create)

    await OutboundLink.bulk_insert_links(
        [
            {
                "source_page_id": 1,
                "target_url": "https://example.com/about",
                "is_internal": False,
                "anchor_text": "About us",
            }
        ]
    )

    inserted = captured["instances"]
    assert len(inserted) == 1
    assert inserted[0].target_url == "https://example.com/about"
    assert inserted[0].anchor_text == "About us"
    assert captured["kwargs"]["ignore_conflicts"] is True