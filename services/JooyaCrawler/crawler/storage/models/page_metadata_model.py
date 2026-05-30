from tortoise import fields, models


class PageMetadata(models.Model):
    """
    Lean per-page metadata used for identity, duplicate detection and routing.

    Heavy and high-churn analytics live in ``PageMetadataAnalytics`` so recrawls
    can update quality/language/spam diagnostics without rewriting the core row.
    """

    id = fields.IntField(pk=True)

    page = fields.OneToOneField(
        "models.CrawledPage",
        related_name="metadata",
        on_delete=fields.CASCADE,
    )

    # Canonical/routing fields that are frequently used by crawler decisions.
    canonical_url = fields.CharField(max_length=2048, null=True)
    extractor_version = fields.CharField(max_length=32, null=True)
    is_feed = fields.BooleanField(default=False)
    is_feed_hint_by_url = fields.BooleanField(default=False)
    is_feed_detected_by_content = fields.BooleanField(default=False)
    document_kind_detected = fields.CharField(max_length=32, null=True)
    is_feed_or_category = fields.BooleanField(default=False)
    skip_indexing = fields.BooleanField(default=False, index=True)

    # Deduplication-critical fields. Keep these in the core row because exact
    # and near-duplicate lookups are on the crawler hot path.
    hash_text = fields.CharField(max_length=64, index=True)
    hash_html = fields.CharField(max_length=64, null=True, index=True)
    near_dup_fingerprint = fields.CharField(max_length=16, null=True)
    page_domain = fields.CharField(max_length=255, null=True)
    source_id = fields.IntField(null=True)
    is_exact_duplicate = fields.BooleanField(default=False)
    is_near_duplicate = fields.BooleanField(default=False)
    duplicate_of_page_id = fields.IntField(null=True, index=True)

    class Meta:
        table = "page_metadata"
        indexes = (
            ("page_domain", "source_id", "hash_text"),
            ("page_domain", "source_id", "near_dup_fingerprint"),
            ("skip_indexing", "is_exact_duplicate", "is_near_duplicate"),
        )


class PageMetadataAnalytics(models.Model):
    """
    Extended, volatile analytics for a crawled page.

    This one-to-one table stores quality, language, spam and extraction-detail
    metrics that change often or carry wider JSON payloads. It intentionally has
    no broad per-column indexes; add only query-path indexes when a consumer
    proves a need for them.
    """

    id = fields.IntField(pk=True)

    metadata = fields.OneToOneField(
        "models.PageMetadata",
        related_name="analytics",
        on_delete=fields.CASCADE,
    )

    html_length = fields.IntField(null=True)
    text_length = fields.IntField(null=True)
    link_count = fields.IntField(default=0)
    language = fields.CharField(max_length=16, null=True)
    keywords = fields.JSONField(null=True)

    content_score = fields.IntField(null=True)
    content_quality = fields.CharField(max_length=8, null=True)
    quality_confidence = fields.FloatField(null=True)
    extraction_method = fields.CharField(max_length=64, null=True)
    word_count = fields.IntField(null=True)
    longest_block = fields.IntField(null=True)
    link_density = fields.FloatField(null=True)
    short_word_ratio = fields.FloatField(null=True)
    repetition_penalty = fields.FloatField(null=True)
    unique_word_ratio = fields.FloatField(null=True)
    unique_word_ratio_norm = fields.FloatField(null=True)
    unique_word_ratio_raw = fields.FloatField(null=True)
    boilerplate_ratio = fields.FloatField(null=True)
    near_dup_score = fields.FloatField(null=True)

    language_confidence = fields.FloatField(null=True)
    language_token_purity = fields.FloatField(null=True)
    language_script_consistency = fields.FloatField(null=True)
    language_gate_triggered = fields.BooleanField(default=False)

    spam_score = fields.FloatField(null=True)
    spam_flags = fields.JSONField(null=True)
    spam_gate_triggered = fields.BooleanField(default=False)

    class Meta:
        table = "page_metadata_analytics"

    async def save(self, *args, **kwargs):  # type: ignore[override]
        if self.link_count is None:
            self.link_count = 0
        await super().save(*args, **kwargs)
