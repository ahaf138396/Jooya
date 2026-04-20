from tortoise import fields, models


class CrawlQueueCompatView(models.Model):
    """Deprecated compatibility model backed by read-only `crawl_queue` view."""

    id = fields.IntField(pk=True)
    url = fields.CharField(max_length=2048)
    status = fields.CharField(max_length=20)
    priority = fields.IntField()
    scheduled_at = fields.DatetimeField()
    last_attempt_at = fields.DatetimeField(null=True)
    error_count = fields.IntField()

    class Meta:
        table = "crawl_queue"
        indexes = ("status", "priority")
