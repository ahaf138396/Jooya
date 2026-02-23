from tortoise import fields, models


class PageDecision(models.Model):
    id = fields.IntField(pk=True)

    page = fields.ForeignKeyField(
        "models.CrawledPage",   # ✅ درست است
        related_name="decisions",
        on_delete=fields.CASCADE,
    )

    decision_version = fields.CharField(max_length=64)

    content_quality = fields.CharField(max_length=8)
    content_score = fields.IntField(null=True)
    skip_indexing = fields.BooleanField()

    decided_at = fields.DatetimeField(auto_now_add=True)

    class Meta:
        table = "page_decisions"
        unique_together = ("page", "decision_version")
