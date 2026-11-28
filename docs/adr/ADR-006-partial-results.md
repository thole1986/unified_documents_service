# ADR-006: Partial results

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
200 PARTIAL if one provider succeeds, 503 if neither; empty is successful.

## Alternatives
Fail entire request or cached fallback.

## Consequences and validation
UI must show incompleteness; test all combinations.

## Review
Developer approval and implementation evidence pending.
