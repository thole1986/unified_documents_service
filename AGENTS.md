# Agent instructions

## Mission
Implement Keyloop Scenario D according to SYSTEM_DESIGN.md, PLAN.md and docs/en/adr. Do not treat proposed designs as tested facts. Start with repository inspection and Phase 1 approval; then execute one approved phase at a time. Do not rewrite unrelated code.

## Workflow
1. Read governing documents and inspect git status, existing files and dependencies.
2. State phase, intended changes, acceptance criteria and assumptions.
3. Implement smallest coherent change; add tests alongside code.
4. Run relevant tests, lint, formatting and type checks; report actual commands and results.
5. Summarize changed files, limitations, unresolved risks and next phase; update PLAN progress and GENAI_USAGE evidence. Stop for review before next phase.

## Architecture rules
- Domain has no HTTPX/FastAPI dependencies; application depends on ports, not concrete adapters. Bootstrap wires dependencies.
- Async I/O end to end; no blocking sleep or synchronous HTTP in async paths.
- Lifespan owns clients, breaker state and semaphores; close resources reliably.
- Keep providers independent. No database, broker, cache or new infrastructure without approved ADR.
- Preserve API contract, source identity, stable sorting and explicit partial outcomes.
- Expected provider errors become typed results; unexpected bugs remain errors. Never swallow cancellation or return fake empty success.
- Use monotonic deadlines; retry only allowlisted transient errors; bound retries and queues. Test breaker concurrency and stale completion behavior before declaring it correct.

## Quality and security
- Type annotations, focused functions, explicit dependencies, meaningful names; Ruff formatting; no speculative abstraction.
- Pin dependencies after checking compatibility. Do not invent library APIs; inspect installed versions or official docs.
- Never commit secrets, real customer data or raw documents. Redact VIN and sensitive URL attributes from telemetry. Fixed upstream destinations; no redirects or arbitrary URL fetching.
- Fault injection is dev/test only. Local demo auth omission must be documented; never claim production readiness.
- Do not delete user work, reset git, push, publish or deploy without explicit approval.

## Acceptance criteria
- Valid VIN returns consolidated source-labelled documents; invalid VIN returns 422 without upstream calls.
- Concurrent calls proven by synchronization test, not only timing.
- Both successful including empty -> COMPLETE/200; one successful -> PARTIAL/200; neither -> UNAVAILABLE/503.
- Retry transient only, max three attempts and within deadline; no retry on cancellation, open breaker or local overload.
- Separate breakers and bulkheads; OPEN makes no upstream call; single half-open probe; no leaked tasks or permits.
- UI clearly distinguishes loading, empty, partial and unavailable; older search cannot overwrite newer result.
- Logs, metrics and traces correlate without sensitive data; no high-cardinality labels.
- Tests must assert behavior, not merely coverage; do not weaken assertions to make tests pass.

## Reporting template
Phase / changes / decisions / commands executed / test results / unmet criteria / risks / next step. If blocked, state blocker and do not fabricate success. Record AI suggestions separately from developer-approved decisions.
