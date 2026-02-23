from tortoise import fields, models


class PageMetadata(models.Model):
    """
    متادیتا و مشخصات تحلیلی صفحات.
    """
    id = fields.IntField(pk=True)

    page = fields.OneToOneField(
        "models.CrawledPage",
        related_name="metadata",
        on_delete=fields.CASCADE,
    )


    html_length = fields.IntField(null=True)
    text_length = fields.IntField(null=True)
    link_count = fields.IntField(default=0)
    language = fields.CharField(max_length=16, null=True, index=True)

    # برای پیدا کردن صفحات تکراری
    hash_text = fields.CharField(max_length=64, index=True)
    hash_html = fields.CharField(max_length=64, null=True, index=True)
    near_dup_fingerprint = fields.CharField(max_length=16, null=True, index=True)
    page_domain = fields.CharField(max_length=255, null=True, index=True)
    source_id = fields.IntField(null=True, index=True)

    extractor_version = fields.CharField(max_length=32, null=True, index=True)
    canonical_url = fields.CharField(max_length=2048, null=True, index=True)

    # مثلا لیست کلمات کلیدی اصلی صفحه
    keywords = fields.JSONField(null=True)

    is_feed = fields.BooleanField(default=False, index=True)
    is_feed_hint_by_url = fields.BooleanField(default=False, index=True)
    is_feed_detected_by_content = fields.BooleanField(default=False, index=True)
    document_kind_detected = fields.CharField(max_length=32, null=True, index=True)
    content_score = fields.IntField(null=True)
    content_quality = fields.CharField(max_length=8, null=True, index=True)
    quality_confidence = fields.FloatField(null=True)
    extraction_method = fields.CharField(max_length=64, null=True, index=True)
    word_count = fields.IntField(null=True)
    longest_block = fields.IntField(null=True)
    link_density = fields.FloatField(null=True)
    short_word_ratio = fields.FloatField(null=True)
    repetition_penalty = fields.FloatField(null=True)
    unique_word_ratio = fields.FloatField(null=True)
    unique_word_ratio_norm = fields.FloatField(null=True)
    unique_word_ratio_raw = fields.FloatField(null=True)
    boilerplate_ratio = fields.FloatField(null=True)
    is_feed_or_category = fields.BooleanField(default=False, index=True)
    skip_indexing = fields.BooleanField(default=False, index=True)
    language_confidence = fields.FloatField(null=True, index=True)
    language_token_purity = fields.FloatField(null=True)
    language_script_consistency = fields.FloatField(null=True)
    language_gate_triggered = fields.BooleanField(default=False, index=True)
    is_exact_duplicate = fields.BooleanField(default=False, index=True)
    is_near_duplicate = fields.BooleanField(default=False, index=True)
    duplicate_of_page_id = fields.IntField(null=True, index=True)
    near_dup_score = fields.FloatField(null=True)
    spam_score = fields.FloatField(null=True, index=True)
    spam_flags = fields.JSONField(null=True)
    spam_gate_triggered = fields.BooleanField(default=False, index=True)

    class Meta:
        table = "page_metadata"
        indexes = ("hash_text", "hash_html")

    async def save(self, *args, **kwargs):  # type: ignore[override]
        if self.link_count is None:
            self.link_count = 0
        await super().save(*args, **kwargs)
