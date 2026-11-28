# ADR-002: Scatter-gather

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Run both providers concurrently and preserve completed results.

## Alternatives
Sequential calls; simpler but additive latency.

## Consequences and validation
Test overlap with barriers and cleanup on cancellation.

## Review
Developer approval and implementation evidence pending.
