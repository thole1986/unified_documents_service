# ADR-006: Partial results

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
With the two registered sources, return 200 COMPLETE if both succeed,
200 PARTIAL if exactly one succeeds, and 503 UNAVAILABLE if neither succeeds.
An empty success counts as available. A failed source has a null document count.

## Alternatives
Fail entire request or cached fallback.

## Consequences and validation
UI must show incompleteness; test all combinations.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## Phase 09 implementation evidence (2026-11-29)

The same search envelope carries all three outcomes.
The aggregator catches typed provider failures and lets unexpected errors
propagate to the sanitized HTTP 500 handler.
Phase 09 browser smoke confirmed a warning for partial results with and without
documents and a separate unavailable state. [Outcome tests](../../../tests/test_search.py) · [Browser evidence](../PHASE_09_REPORT.md)

## Phase 06 implementation evidence (2026-11-29)

The UI displays a partial warning when one source fails, including when the
available source returns zero documents. Component tests cover that case and
distinguish it from a complete empty result and an unavailable search.
