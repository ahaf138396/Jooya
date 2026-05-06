# Data Contract: Radar ↔ Crawler Source of Truth

## Scope
This document defines ownership and write boundaries between **Jooya Radar** and **JooyaCrawler** to eliminate ambiguity in queueing, lifecycle, and data mutation.

## Queue Owner
- **Canonical queue owner: Radar** (`urls_frontier` in Radar Postgres).
- Radar is the only service allowed to:
  - create scheduled crawl tasks,
  - upsert task state for seed/discovery/recrawl planning,
  - set scheduling metadata (`scheduled_for`, `last_scheduled_at`, `priority`, `task_kind`).
- Crawler only consumes scheduled items and reports execution outcomes.

## Write Boundaries
### Radar write boundary
Radar may write:
- Source definitions and source activation state.
- Frontier planning fields (status transitions for planning and forced recrawl).
- Robots cache/state used for pre-fetch validation.

Radar must not write:
- Final content payloads in crawler content stores.
- Extraction-specific quality metrics produced during fetch/parse runtime.

### Crawler write boundary
Crawler may write:
- Execution outcomes for claimed tasks (HTTP status, error code/category, terminal task status).
- Parsed content artifacts and metadata in crawler-managed stores.
- Runtime observability and crawl-error logs.

Crawler must not write:
- Source ownership metadata (`source`, crawl policy authority fields).
- Radar scheduling policy knobs.
- New queue entries outside Radar-controlled bootstrap APIs/workflows.

## Lifecycle Owner
- **Source lifecycle owner: Radar**
  - Source create/update/deactivate.
  - Recrawl policy defaults and scheduler limits.
- **Task execution lifecycle owner: Shared with strict phase split**
  - Radar owns: `PENDING`/`SCHEDULED` planning and reschedule intent.
  - Crawler owns: in-flight execution and terminal result emission (`DONE`/`FAILED`/`SKIPPED_ROBOTS` updates from execution result).

## Conflict Resolution Rule
If both services attempt to mutate the same queue record field, **Radar policy fields win** and **Crawler execution result fields win**. Cross-boundary writes are treated as contract violations.

## Correlation ID Propagation Contract
- Shared field name across Radar and Crawler is **`correlation_id`**.
- Radar must persist `correlation_id` on each scheduled/enqueued `urls_frontier` record.
- Crawler must read `correlation_id` when dequeuing for structured logs and traceability.
- `correlation_id` must **not** be used as a metric label or high-cardinality log context label.

## Non-Goals
- This contract does not define API schema details.
- This contract does not replace per-table migration ownership docs.
