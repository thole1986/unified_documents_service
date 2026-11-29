# ADR-008: Independent bulkheads

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Separate pools and semaphores, ten attempts per provider, 100ms acquisition budget. Release before backoff.

## Alternatives
Shared pool; less configuration but cross-provider contention.

## Consequences and validation
Tune limits with load tests; reject local overload without retry.

## Review
Developer approval and implementation evidence pending.
