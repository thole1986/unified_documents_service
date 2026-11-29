# ADR-003: Ports and adapters

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Use a provider protocol and a source-aware HTTP adapter with separate schema mappings.

## Alternatives
Direct HTTP in router; fewer files but tighter coupling.

## Consequences and validation
Keep abstractions small; test with fake providers.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

`Provider` exposes `source` and async `fetch_documents`. A single `HttpProvider` implementation maps each source's distinct schema. `ResilientProvider` wraps that same port. Bootstrap is the composition root that creates both provider instances. The search registers an ordered collection of unique sources and does not import HTTPX. [Port](../../../app/application/search.py) ? [HTTP adapter](../../../app/infrastructure/http_provider.py) ? [Provider registration tests](../../../tests/test_resilience.py)
