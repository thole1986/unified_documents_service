# Implementation plan — Unified Document Viewer

Status: Phase 06 UI implemented locally and pending browser demo and review. Backend Phases 2-5 and 7-9 are implemented locally. Full Phase 08/09 gates remain incomplete. Source-snapshot container startup and backend demo verified. Read SYSTEM_DESIGN.md, AGENTS.md and ADRs first. Work in small reviewable changes. Core challenge requirements take precedence over optional polish.

## Phase 1 — Design approval
- [ ] Review requirements, diagrams, contracts, failure matrix and ADRs.
- [ ] Confirm metadata-only scope, local synthetic-data security assumptions and frontend.
- [ ] Resolve discrepancies before implementation.
Gate: developer approves design; record decisions in ADRs.

## Phase 2 — Foundation
- [x] Reuse the existing root app/ for backend packages and add tests, mock-services, frontend and observability directories.
- [x] Set up Python 3.12 pyproject, pinned dependencies, Ruff, type checker, pytest and CI.
- [x] Implement app factory, settings, lifespan, health endpoints, request IDs and sanitized exception handlers.
- [x] Add Dockerfiles, Compose, .env.example, gitignore and README commands (PowerShell-compatible).
Gate: startup/shutdown tests, lint/type checks, health smoke test; no external credentials needed.

## Phase 3 — Independent mock APIs
- [x] Implement Sales and Service FastAPI apps with different schemas as specified.
- [x] Seed shared VIN 1HGCM82633A004352, one empty VIN, overlapping IDs, multiple dates.
- [x] Add deterministic normal, empty, slow, unavailable, flaky, rate_limited and invalid_schema modes for dev/test only. Reset state between tests.
Gate: both APIs independently runnable; contract tests pass; no real customer data.

## Phase 4 — Core aggregation
- [x] Define domain models, provider Protocol, typed errors and result DTOs.
- [x] Implement HTTPX clients and adapters, strict schema validation, VIN matching, UTC conversion, ID mapping and payload limits.
- [x] Implement concurrent aggregator, stable sorting, deduplication and outcome matrix.
- [x] Expose GET endpoint and OpenAPI examples.
Gate: both mock sources visible, invalid VIN causes zero calls, barrier-based test proves overlap, empty/partial/503 cases pass.

## Phase 5 — Resilience
- [x] Implement monotonic deadlines and hard attempt timeout; preserve completed branches, cancel and await pending tasks.
- [x] Add Tenacity transient-only retry with jitter and remaining-budget checks.
- [x] Add per-provider semaphore and bounded acquisition; release before retry sleep.
- [x] Evaluate aiobreaker async concurrency, exclusions, timeout accounting and half-open behavior. Record findings; use tested alternative if needed.
- [x] Wire independent lifecycle-owned policies; configure limits via settings.
Gate: retry counts, no retry for permanent errors, timeout budget, OPEN zero calls, single half-open probe, stale completion, cancellation and isolation tests pass.

## Phase 6 — Minimal UI (core delivery)
- [x] Build React/TypeScript/Vite search form, consolidated list and source labels.
- [x] Handle loading, validation, empty, partial, unavailable and unexpected errors; prevent stale response overwriting newer search.
- [x] Use accessible labels and keyboard navigation; same-origin proxy or restricted CORS.
Gate: browser demo satisfies all three core requirements; partial warning visible even when zero documents returned.
Browser demo remains pending. See [Phase 06 report](docs/en/PHASE_06_REPORT.md) for component tests and live HTTP proxy verification.

## Phase 7 — Observability
- [x] Add structured events and redaction tests; trace context propagation to both mocks.
- [x] Instrument low-cardinality metrics and separate logical calls from attempts.
- [x] Integrate the existing Prometheus, Grafana and Elastic APM stack with a Compose override, panel queries and trace walkthrough. External stack smoke test pending.
Gate: logs correlate, metrics show retries and partial outcomes, traces demonstrate overlapping calls; no sensitive payloads or VIN in telemetry.

## Phase 8 — Quality and measurement
- [ ] Run unit, integration, contract, resilience and browser smoke tests.
- [x] Use fake clocks or injected waits for policy tests; use barriers for concurrency; use real containers for network smoke tests.
- [x] Run documented light-load benchmark and report measured latency/throughput/error ratio; test one provider unavailable and recovery.
- [x] Review dependency pins, secret scanning, input boundaries, resource cleanup and known limitations.
Gate: CI green, no known critical defects, measured results documented without fabricated numbers.
Backend suites pass locally and in Docker. Browser smoke and hosted CI remain
unverified. Deadline/queue integration tests retain short
real async timeouts. See docs/en/PHASE_08_REPORT.md for evidence and limitations.

## Phase 9 — Submission
- [ ] Verify clean checkout with docker compose up --build.
- [x] Document demo VINs, API examples, commands, assumptions and troubleshooting.
- [x] Update design and ADRs to reflect actual implementation; update GENAI_USAGE.md with actual evidence and recorded human requests (individual ADR approvals remain unrecorded).
- [x] Demo backend normal search, empty result, transient retry, partial outage, breaker open and recovery. Browser demo remains pending.
Gate: reviewer can run project without private services; every core requirement has evidence.
Backend source-only snapshot build and demos passed. Final committed clean-checkout
and UI evidence remain outstanding; Phase 09 is not fully accepted. See docs/en/PHASE_09_REPORT.md.

## Suggested commands (implement in Phase 2)
```powershell
 docker compose up --build
 docker compose -f compose.yaml -f compose.observability.yaml up --build
 python -m pytest
 python -m ruff check .
 python -m ruff format --check .
```
The backend checks run from the project root. See README.md for verified local commands. The optional observability override requires a separately managed external stack.

## Progress log
| Phase | Status | Evidence |
|---|---|---|
| 1 | Drafted, pending approval | Design bundle |
| 2 | Implemented locally, pending review | 2 tests passed, Ruff and mypy passed, Uvicorn HTTP smoke passed, Compose config parsed. Docker engine unavailable and hosted CI unverified. |
| 3 | Implemented locally, pending review | 19 tests passed overall; both mock processes served HTTP; lint, format, types and Compose config passed. |
| 4 | Implemented locally, pending review | 34 tests passed overall, including a synchronization barrier and outcome matrix. Local HTTP smoke returned COMPLETE with 4 documents. Ruff, mypy and Compose config passed. |
| 5 | Implemented locally, pending review | 44 tests passed overall; lint, format and mypy passed. Local flaky Sales recovered and search returned 4 documents. |
| 6 | Implemented locally, browser demo and review pending | 21 frontend tests pass. Build, types, lint and formatting pass. Live HTTP proxy smoke passes for populated and empty VINs. |
| 7 | Implemented locally, pending stack verification | Telemetry redaction/correlation test, lint, format, mypy and merged Compose config passed. |
| 8 | Backend checks and measurement implemented; pending review, full gate incomplete | 53 tests pass locally and in Docker; Ruff, mypy and dependency compatibility pass. Normal/outage/recovery benchmark recorded in docs/en/PHASE_08_REPORT.md. UI absent; hosted CI unverified. |
| 9 | Backend submission implemented; pending review, full gate incomplete | 57 tests, Ruff, mypy and compatibility passed; source-snapshot Compose build, normal/empty/retry/partial/open/recovery demos passed. UI and final committed clean checkout pending. |

## Foundation refactor (2026-11-29)

- Split containerized pytest into Dockerfile.test and compose.test.yaml.
- Moved configuration, lifecycle wiring and metrics routing out of main.py.
- Generalized document aggregation to an ordered collection of provider ports.
- Verified 50 tests in Docker; Ruff and mypy passed locally.

## Phase 09 progress (2026-11-29)

User requested Phase 09. Added independent default Compose mocks, asserted API demo, regression tests and submission documentation. Individual ADR acceptance is not inferred. See docs/en/PHASE_09_REPORT.md for exact commands/results and remaining gates. Stop for review; no Phase 06 implementation, commit, push or deployment performed.
