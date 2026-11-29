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
Individual developer ADR approval remains unrecorded. Implementation evidence follows; tests do not imply approval.

## Phase 09 implementation evidence (2026-11-29)

Implemented in app/bootstrap.py and app/main.py; lifespan cleanup is covered by tests/test_quality.py. Configuration uses dataclasses/environment reads, not pydantic-settings.
