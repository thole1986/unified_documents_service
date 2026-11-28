# ADR-007: Bounded retry and deadlines

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Tenacity transient-only retry, max three attempts, jitter, 1s attempt, 2.5s provider and 3s aggregation deadlines. No 429 retry in MVP.

## Alternatives
Unbounded retries or no retry.

## Consequences and validation
Retry amplification and latency; test remaining budget and cancellation.

## Review
Developer approval and implementation evidence pending.
