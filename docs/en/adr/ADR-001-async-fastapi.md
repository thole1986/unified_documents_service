# ADR-001: Async FastAPI

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Use FastAPI and HTTPX async with lifespan-owned clients.

## Alternatives
Synchronous Flask/requests; simpler but blocks workers during I/O.

## Consequences and validation
Requires cancellation and resource lifecycle tests.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

FastAPI lifespan owns one HTTPX client per provider and uses `AsyncExitStack` to close initialized resources on shutdown and exceptional exit. Readiness follows startup and teardown, independently of provider availability. Configuration uses dataclasses and environment reads. [Wiring](../../../app/bootstrap.py) ? [Lifecycle tests](../../../tests/test_quality.py) ? [Health tests](../../../tests/test_foundation.py)
