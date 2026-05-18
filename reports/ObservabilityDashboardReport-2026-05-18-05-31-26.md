# Observability Dashboard Update Report

## Scope
- Dashboard: `services/JooyaCrawler/crawler/monitoring/granfa/jooya_content_observability_dashboard.json`
- Metrics server: `services/JooyaCrawler/crawler/monitoring/metrics_server.py`

## Changes
1. Added/standardized the 3 required standard panels:
   - Queue Lag
   - Throughput (pages/min)
   - Error Rate (%)
2. Unified panel naming with Persian/English bilingual convention: `فارسی / English`.
3. Added alert thresholds and concise runbook guidance directly in each standard panel `description`.
4. Added missing metric definition in metrics server:
   - `jooya_error_rate_ratio` (Gauge in [0,1], directly usable for alerting/dashboards without query-side recomputation).

## Alert recommendations
- Queue Lag:
  - Warning: `> 2000` for 10m
  - Critical: `> 5000` for 10m
- Throughput:
  - Warning: `< 40 pages/min` for 15m
  - Critical: `< 20 pages/min` for 15m
- Error Rate:
  - Warning: `> 2%` for 10m
  - Critical: `> 5%` for 10m

## Notes
- Error Rate panel now uses direct metric:
  - `100 * avg(jooya_error_rate_ratio)`
- Throughput panel uses:
  - `sum(rate(jooya_crawled_pages_total[5m])) * 60`
- Queue Lag panel uses:
  - `max(jooya_queue_pending)`
