# ADR-004: No database

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Keep initial search read-only without persistence, cache or broker.

## Alternatives
Postgres/Redis/Kafka; useful only with additional requirements.

## Consequences and validation
No historical search or stale fallback.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

The runtime queries both sources for each valid search. Responses carry `Cache-Control: no-store`. The two mock APIs own their synthetic fixtures. Breaker state and metrics are in memory, and the optional telemetry stack sits outside the search data path. [API route](../../../app/api/documents.py) ? [Compose services](../../../compose.yaml)
