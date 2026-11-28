# ADR-001: Async FastAPI

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Use FastAPI and HTTPX async with lifespan-owned clients.

## Alternatives
Synchronous Flask/requests; simpler but blocks workers during I/O.

## Consequences and validation
Requires cancellation and resource lifecycle tests.

## Review
Developer approval and implementation evidence pending.
