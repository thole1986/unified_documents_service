# ADR-002: Scatter-gather

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Run both providers concurrently and preserve completed results.

## Alternatives
Sequential calls; simpler but additive latency.

## Consequences and validation
Test overlap with barriers and cleanup on cancellation.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

`SearchDocuments` starts a task per registered provider and passes each the same absolute monotonic search deadline. Each task converts expected provider failures into outcomes. The `finally` block cancels unfinished tasks and awaits cleanup when the caller cancels or an unexpected error escapes. Gather preserves registration order even when completion order differs. [Search](../../../app/application/search.py) ? [Event barrier test](../../../tests/test_search.py) ? [Deadline tests](../../../tests/test_resilience.py)
