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
Individual developer ADR approval remains unrecorded. Implementation evidence follows; tests do not imply approval.

## Phase 09 implementation evidence (2026-11-29)

Backend outcome matrix is implemented and tested in tests/test_search.py. UI warning remains unimplemented.
