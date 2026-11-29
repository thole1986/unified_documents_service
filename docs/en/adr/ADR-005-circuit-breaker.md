# ADR-005: Independent circuit breakers

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Per-provider process-local breaker, five counted failures, 30s cooldown, one half-open probe. Verify aiobreaker or use tested alternative.

## Alternatives
Shared Redis state or no breaker.

## Consequences and validation
Replica states differ; test deadline accounting, exclusions, stale completions and concurrent probes.

## Review
Individual developer ADR approval remains unrecorded. Implementation evidence follows; tests do not imply approval.

## Phase 5 evaluation

The aiobreaker 1.1.0 [state source](https://aiobreaker.netlify.app/_modules/aiobreaker/state)
uses wall time for cooldown, enters half-open without reserving a single
async probe, and handles excluded errors as success. The async completion
handlers also lack generation checks. An outer async timeout reaches the
guarded coroutine as cancellation, so provider deadline conversion belongs
inside the logical call boundary to be counted.

The implementation uses a loop-local state machine. Admission and completion
are synchronous sections with no suspension points, so tasks on the same
event loop cannot interleave these transitions. Generation tickets discard
stale completions, cancellation releases the probe without declaring
recovery, and provider deadline expiry is converted inside the breaker
boundary. This assumes one owning event loop per provider instance.
Phase 5 tests exercise these cases. Design status remains pending review.

## Phase 09 implementation evidence (2026-11-29)

Custom loop-local generation-ticket breaker is implemented; aiobreaker is not a dependency. tests/test_resilience.py covers single probe, stale completion and cancellation.
