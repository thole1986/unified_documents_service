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
Developer approval and implementation evidence pending.
