# ADR-004: No database

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Keep initial search read-only without persistence, cache or broker.

## Alternatives
Postgres/Redis/Kafka; useful only with additional requirements.

## Consequences and validation
No historical search or stale fallback.

## Review
Developer approval and implementation evidence pending.
