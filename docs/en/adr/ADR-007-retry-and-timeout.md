# ADR-007: Bounded retry and deadlines

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Tenacity transient-only retry, max three attempts, jitter, 1s attempt, 2.5s provider and 3s aggregation deadlines. No 429 retry in MVP.

## Alternatives
Unbounded retries or no retry.

## Consequences and validation
Retry amplification and latency; test remaining budget and cancellation.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

Tenacity retries typed transient failures. HTTP 502/503/504, connect/read timeouts, connect/read transport errors and the per-attempt deadline are eligible. A provider gets up to three attempts within 2.5 seconds, with a 1-second attempt cap and randomized exponential backoff. Queueing and backoff consume provider budget. If the next wait cannot fit, the last failure is raised. A half-open probe gets one attempt. The application applies a separate 3-second search deadline. [Defaults](../../../app/core/resilience_config.py) ? [Classification](../../../app/infrastructure/http_provider.py) ? [Retry and deadline tests](../../../tests/test_resilience.py)
