# OpenSearchIndexerReport-2026-05-30-06-06-52

## خلاصه اجرایی
این گزارش تغییرات انجام‌شده برای تولیدی‌سازی سرویس `services/opensearch_indexer.py` را مستند می‌کند. پیاده‌سازی جدید یک entrypoint قابل اجرا، پیکربندی مبتنی بر env، قرارداد مصرف صف، bulk upsert، idempotency، retry با exponential backoff، dead-letter path، لاگ‌گذاری ساختاریافته و متریک‌های Prometheus را فراهم می‌کند.

## فایل‌های تغییرکرده
- `services/opensearch_indexer.py`
  - اضافه‌شدن پیاده‌سازی کامل سرویس ایندکس‌کننده OpenSearch.
  - تعریف `IndexerConfig` برای خواندن تنظیمات از env.
  - تعریف `QueueConsumer` به‌عنوان قرارداد صف و `JsonlQueueConsumer` برای JSONL/stdin replay ingestion.
  - تعریف `OpenSearchIndexerService` با bulk upsert، retry، dead-letter و metrics.
- `services/JooyaCrawler/tests/test_opensearch_indexer.py`
  - اضافه‌شدن تست‌های واحد و integration-style mock برای idempotency، bulk body، موفقیت batch، retry خطاهای transient، تفکیک خطاهای transient/permanent، invalid payload و JSONL DLQ.
- `services/JooyaCrawler/requirements.txt`
  - اضافه‌شدن `opensearch-py` برای امکان ساخت کلاینت واقعی OpenSearch در محیط production.

## جزئیات فنی پیاده‌سازی

### 1. Entry point و initialization کلاینت OpenSearch از env
- entrypoint از طریق `main()` و اجرای مستقیم فایل پشتیبانی می‌شود.
- تنظیمات کلیدی از env خوانده می‌شوند:
  - `OPENSEARCH_URL`
  - `OPENSEARCH_USERNAME`
  - `OPENSEARCH_PASSWORD`
  - `OPENSEARCH_VERIFY_CERTS`
  - `OPENSEARCH_INDEX`
  - `OPENSEARCH_TIMEOUT_SECONDS`
  - `INDEXER_METRICS_PORT`
- کلاینت با `opensearchpy.OpenSearch` ساخته می‌شود.

### 2. قرارداد مصرف صف و batching
- قرارداد `QueueConsumer` شامل متدهای زیر است:
  - `receive(max_messages, wait_seconds)`
  - `ack(messages)`
  - `nack(messages, reason)`
  - `dead_letter(records)`
  - `lag()`
- پیاده‌سازی `JsonlQueueConsumer` برای ingestion از فایل JSONL یا stdin فراهم شده است.
- batching با `INDEXER_BATCH_SIZE` و `INDEXER_FLUSH_INTERVAL_SECONDS` کنترل می‌شود.
- OpenSearch bulk body به‌صورت NDJSON و با action `update` ساخته می‌شود.

### 3. Retry policy
- خطاهای transient شامل HTTP statusهای `408`, `409`, `425`, `429`, `500`, `502`, `503`, `504` و exceptionهای اتصال/timeout هستند.
- retry با exponential backoff انجام می‌شود:
  - `INDEXER_INITIAL_BACKOFF_SECONDS`
  - `INDEXER_MAX_BACKOFF_SECONDS`
  - `INDEXER_MAX_ATTEMPTS`
- retry هم برای خطای کل bulk request و هم برای item-level bulk failures پشتیبانی می‌شود.

### 4. Dead-letter و structured error logging
- رکوردهای شکست با `DeadLetterRecord` مدل‌سازی شده‌اند.
- failure path پیش‌فرض: `reports/opensearch-indexer-dead-letter.jsonl`
- خطاهای invalid payload، خطاهای non-retryable bulk item و خطاهای exhausted retry به DLQ منتقل می‌شوند.
- لاگ‌ها با پیام‌های ثابت و `extra` fields ثبت می‌شوند تا توسط log collectors قابل parse و فیلتر باشند.

### 5. Idempotency برای replay
- شناسه سند به‌صورت deterministic ساخته می‌شود:
  1. اولویت با `document_id` یا `id` داخل سند است.
  2. در صورت نبود ID، hash پایدار از `canonical_url` یا `url` ساخته می‌شود.
  3. در صورت نبود URL، hash از JSON canonical کل سند ساخته می‌شود.
- عملیات OpenSearch با `update` و `doc_as_upsert: true` انجام می‌شود؛ بنابراین replay باعث ایجاد duplicate نمی‌شود و آخرین نسخه سند upsert می‌گردد.

### 6. Metrics
متریک‌های Prometheus اضافه‌شده:
- `jooya_opensearch_index_success_total`
- `jooya_opensearch_index_retry_total`
- `jooya_opensearch_index_failure_total`
- `jooya_opensearch_indexer_queue_lag`
- `jooya_opensearch_indexer_batch_latency_seconds`

### 7. تست‌ها و نتایج
فرمان‌های اجراشده:

```bash
python -m py_compile services/opensearch_indexer.py services/JooyaCrawler/tests/test_opensearch_indexer.py
python -m pytest services/JooyaCrawler/tests/test_opensearch_indexer.py
cd services/JooyaCrawler && python -m pytest tests/test_opensearch_indexer.py
```

نتیجه:
- `7 passed`
- یک warning موجود مربوط به گزینه `asyncio_default_fixture_loop_scope` در pytest config مشاهده شد و ارتباطی با تغییرات indexer ندارد.

## ریسک‌های باقی‌مانده و پیشنهادهای بعدی
- پیاده‌سازی فعلی یک adapter تولیدی ساده برای JSONL/stdin دارد. برای throughput بالاتر، adapterهای Kafka/SQS/Redis Streams باید همین `QueueConsumer` contract را پیاده‌سازی کنند.
- توصیه می‌شود سرویس indexer به `docker-compose` اضافه شود و تنظیمات env آن در فایل‌های deployment مستند گردد.
- توصیه می‌شود داشبورد Grafana/Prometheus برای متریک‌های جدید اضافه شود.
- توصیه می‌شود mapping/index template اختصاصی OpenSearch برای فیلدهای Jooya documents تعریف شود تا خطاهای mapper در runtime کاهش یابد.
