# ADR-005: Independent circuit breakers

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Per-provider process-local breaker, five counted failures, 30s cooldown, one half-open probe. Use a loop-local state machine with generation tickets.

## Alternatives
Shared Redis state or no breaker.

## Consequences and validation
Replica states differ; test deadline accounting, exclusions, stale completions and concurrent probes.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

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
Phase 5 tests exercise these cases.

## MVP implementation and evidence

The MVP opens a provider circuit after five counted logical failures and uses a 30-second cooldown. A single probe is reserved on admission after cooldown. Success closes the breaker, failure restarts cooldown, and an excluded outcome releases the reservation for another call. A generation change rejects queued or retrying old tickets at the next check and keeps old completions from mutating newer state. Already-running attempts are allowed to finish. [Implementation](../../../app/infrastructure/resilience.py) ? [Concurrency and cancellation tests](../../../tests/test_resilience.py) ? [Network demo](../PHASE_09_REPORT.md)
