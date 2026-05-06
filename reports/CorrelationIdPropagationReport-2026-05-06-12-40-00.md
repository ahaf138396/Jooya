# CorrelationIdPropagationReport

- Added `correlation_id` propagation from Radar scheduler enqueue to frontier persistence.
- Added dequeue structured log propagation in crawler worker without metric label/context cardinality inflation.
- Documented shared `correlation_id` field in `data_contract.md`.
- Added integration test from dequeued frontier task to worker structured log.
