# ADR-008: Independent bulkheads

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Separate pools and semaphores, ten attempts per provider, 100ms acquisition budget. Release before backoff.

## Alternatives
Shared pool; less configuration but cross-provider contention.

## Consequences and validation
Tune limits with load tests; reject local overload without retry.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

Each provider has an independent HTTPX pool and bounded semaphore. Defaults allow ten active attempts and ten queued waiters, with a 100 ms queue deadline. The permit is released in `finally` before Tenacity backoff. Queue rejection and HTTPX pool timeout both surface as `OVERLOADED` without retry or a counted breaker failure. [Policy](../../../app/infrastructure/resilience.py) ? [Isolation tests](../../../tests/test_resilience.py)
