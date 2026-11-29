# ADR-003: Ports and adapters

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Use provider Protocol and separate mapping adapters.

## Alternatives
Direct HTTP in router; fewer files but tighter coupling.

## Consequences and validation
Keep abstractions small; test with fake providers.

## Review
Individual developer ADR approval remains unrecorded. Implementation evidence follows; tests do not imply approval.

## Phase 09 implementation evidence (2026-11-29)

Provider Protocol and application aggregation depend on domain contracts; HTTPX adapters and bootstrap wiring are separate. Multi-provider and duplicate-registration tests exist.
