# Generative AI usage — evidence log

## Design phase (actual activity)
The developer supplied Keyloop Scenario D and requested a FastAPI architecture with Tenacity, circuit breaker and senior architect/developer perspectives. ChatGPT proposed a system design, diagrams, API contracts, resilience policies, observability, security assumptions, testing and delivery roadmap. The developer then requested repository-ready documentation; ChatGPT drafted this bundle.

## Representative prompts (paraphrased)
- Design Phase 1 for the Unified Document Viewer using FastAPI, retry with Tenacity and circuit breaker.
- Produce SYSTEM_DESIGN.md, PLAN.md, AGENTS.md, GENAI_USAGE.md and ADR files for implementation in the project.

## AI-assisted decisions and trade-offs
| Proposal | Alternative | Rationale / validation needed |
|---|---|---|
| Async scatter-gather | Sequential requests | Lower expected latency; prove overlap |
| Ports and adapters | Direct calls in router | Isolate contracts; avoid excess abstraction |
| No database/broker | Persist or queue search | No persistence requirement |
| Partial results | Fail entire request | Preserve available documents; UI warning required |
| Bounded retry and independent breaker | Retry all failures | Reduce amplification; test cancellation and concurrency |
| Optional telemetry profile | Mandatory full stack | Keep demo easy to run |

## Human review and evidence
The developer requested the stack and documentation. Remaining choices are AI-proposed and pending approval. No human review outcome, source-code implementation, library compatibility test, benchmark or deployment has been verified in this design session. Preserve relevant conversation excerpts if permitted; redact sensitive information.

## Implementation evidence template (append actual entries)
| Date / phase | Prompt or task | AI output | Human decision / correction | Verification command and result | Commit or file |
|---|---|---|---|---|---|
| Pending | | | | | |

## Responsible use
Treat generated code as untrusted until reviewed and tested. Verify dependencies, edge cases, licensing and security. Never fabricate test output, human approvals or performance figures. Use synthetic data only; do not send dealership documents or secrets to AI tools. Final submission should distinguish AI assistance from developer decisions and measured evidence.

## Phase 2 implementation evidence

On 2026-11-28 the developer asked to review the existing environment and start
Phase 2. Individual Phase 1 ADR approvals remain unrecorded. The assistant
reused the root app/ and Python 3.12.10 .venv and added the FastAPI foundation,
tests, dependency pins, CI workflow and local Docker configuration.

Local verification: pytest passed 2 tests with a Starlette TestClient
deprecation warning. Ruff lint and format checks passed. Mypy passed on 8
files. uv pip check found all 28 installed packages compatible. Both health
endpoints responded over HTTP on a local Uvicorn process. docker compose
config --quiet passed, but the Docker engine was unavailable. Hosted CI
has not run.

## Phase 3 implementation evidence

The developer requested Phases 3 and 4. The assistant added separate Sales
and Service entry points with independent process state and a shared mock
fixture implementation. Fault controls use dev/test-only environment
settings. The phase boundary is pending review under AGENTS.md.

pytest passed 19 tests (including 17 mock tests) with the existing TestClient
deprecation warning. Ruff lint and format and mypy passed. Both standalone
Uvicorn processes returned the expected payloads over local HTTP. Compose
config parsed; container execution remains unverified.

## Phase 4 implementation evidence

The developer approved proceeding with Phase 4. The assistant implemented
the aggregation route, provider port, HTTPX adapters, canonical mapping,
typed outcomes and contract tests. Retry, hard deadlines, breaker and
bulkheads remain in Phase 5.

Verification on Python 3.12: pytest passed 34 tests (15 new) with the existing
Starlette TestClient warning. Ruff lint/format and strict mypy passed. A local
HTTP smoke test ran backend, Sales and Service as separate Uvicorn processes
and returned COMPLETE with four documents. Compose config parsed. Container
execution and hosted CI remain unverified.

## Phase 5 implementation evidence

The developer requested Phase 5. The assistant inspected the installed
Tenacity implementation and published aiobreaker 1.1.0 source, then used a
small local breaker with generation tickets. See ADR-005 for the source
review and decision. No new runtime dependency was added.

On Python 3.12 pytest passed 44 tests (10 new) with the existing TestClient
deprecation warning. Ruff lint and format and strict mypy passed. Compose
config parsed. A standalone HTTP smoke test with Sales in flaky mode and
Service in normal mode returned COMPLETE with four documents. Hosted CI and
container execution remain unverified.

## Phase 7 implementation evidence

The developer supplied an existing Elastic/Prometheus/Grafana Compose stack
and requested Phase 7 before the UI. The assistant added structured stdout
events, backend metrics, manual spans using route templates and W3C context,
and an external-network Compose override. The integration guide includes
PromQL and Kibana trace verification. No changes were made to the external
Compose project.

Local verification: pytest passed 45 tests including an in-memory trace test
that verifies parent propagation to both mocks, request ID correlation and
absence of VIN, query data and document titles. Ruff, mypy and merged Compose
config passed. Docker daemon access was denied in the workspace, so the live
Prometheus scrape and Elastic ingestion are pending.

## Foundation refactor evidence (2026-11-29)

The developer requested independent Docker tests, lifecycle and configuration
separation, and a provider interface extensible beyond Sales and Service.
The assistant checked the official FastAPI lifespan documentation and retained
asynccontextmanager. Tests cover three-provider outcomes and duplicate source
registration. Docker Compose built the isolated test image and pytest passed
50 tests with the existing Starlette TestClient deprecation warning. Ruff and
mypy passed locally. The running service stack was not restarted.

## Phase 08 implementation evidence (2026-11-29)

The developer explicitly requested Phase 08 with a senior implementation role.
The assistant added an isolated quality Compose project, bounded synthetic-data
benchmark, lifecycle cleanup and benchmark validation tests, and expanded CI
checks. These are AI-assisted implementation choices pending human review;
this task does not record approval of individual proposed ADRs.

Actual verification: 53 pytest tests passed locally and inside a network-disabled
Linux container. Ruff lint/format and strict mypy passed; 41 installed packages
were compatible. Existing Starlette TestClient deprecation warning remains.
A limited filename-only secret-pattern scan found no matches; it is not a full
security or dependency-vulnerability audit.

Three actual 200-request, five-worker network runs against independent containers:
normal P95 31.78ms / 185.99 req/s; Sales stopped P95 34.90ms / 107.06 req/s;
Sales restored after cooldown P95 28.33ms / 202.38 req/s. Each had zero unexpected
errors, with 200 COMPLETE / 200 PARTIAL / 200 COMPLETE respectively. Recovery time
was not measured. Docker root-context traversal hit a Windows cache permission
error; source-only staging allowed builds. The temporary quality stack was removed;
the existing application stack was not restarted.

Full commands, methodology, security review and limitations are recorded in
[Phase 08 report](docs/en/PHASE_08_REPORT.md). Browser smoke awaits the missing
Phase 06 UI; hosted CI and external telemetry ingestion remain unverified.
Phase 09 was not started. No commit, push, publication or deployment was made.

## Phase 09 submission evidence (2026-11-29)

Human request (English paraphrase): Complete Phase 09. The assistant interpreted this
as authorization to implement Phase 09 submission work, not acceptance of every
proposed ADR or authorization to implement the missing Phase 06 UI. AI-assisted
changes: independent mocks in default Compose, an asserted synthetic API demo,
four regression test cases, README, design/ADR reconciliation and evidence report.
Human review of these changes and individual ADR decisions remains pending.

Actual validation: 57 tests passed; Ruff lint/format and strict mypy passed on
31 source files; uv pip check found 41 compatible installed packages. python -m
pip check failed because pip is absent in this uv environment; uv check succeeded.
Source-only Git archive plus candidate Compose built and ran three isolated
containers. Normal/empty/invalid VIN, transient retry (Sales retry counter = 1),
partial outage, Sales CIRCUIT_OPEN and recovery to COMPLETE passed. Backend was
not restarted across recovery. The temporary stack was removed. Full commands,
limitations and requirement evidence are in docs/en/PHASE_09_REPORT.md.

The source snapshot was not a final committed clean checkout. No browser UI,
hosted CI, external ingestion, new benchmark or production readiness is claimed.
Phase 09 backend handoff is prepared; its full gate remains unmet. No commit,
push, publication or deployment was performed. The next work requires review and
Phase 06 UI approval under the one-phase-at-a-time repository workflow.

## Phase 06 implementation evidence (2026-11-29)

The developer requested Phase 06 using React, TypeScript, Tailwind and Vite
with separate components and cyan as the primary color. The assistant selected
a feature-local search hook, a fixed Vite proxy, and runtime response validation.
These implementation choices and the individual ADRs are pending review.

Actual checks on Node.js 24.21.0 include 21 frontend tests, TypeScript and Vite
build, ESLint, Prettier, and a live proxy smoke test with two independent mocks.
The browser control host and native pipe were unavailable. The
[Phase 06 report](docs/en/PHASE_06_REPORT.md) records what was verified and
which browser checks remain.

## Phase 09 follow-up after Phase 06 (2026-11-29)

The developer reported completing Phase 06 and requested full Phase 09 review
and implementation. The assistant reviewed the frontend commit and selected
a static Nginx image with a fixed same-origin API proxy for the Compose demo.
The assistant also adjusted Prettier's line-ending setting and reconciled the
submission docs. These implementation choices are pending developer review.
Individual ADR approvals have not been recorded.

Local evidence: 57 backend and 21 frontend tests passed, plus lint, format,
types and dependency compatibility checks. Compose built all four services
and the clean runtime checkout passed API and headless Edge smoke. Edge also
exercised loading, normal and empty searches, partial results with zero
documents and unavailability. The backend demo recorded one Sales retry,
CIRCUIT_OPEN and recovery after cooldown with backend uptime preserved.
The Phase 09 report records the commands and evidence. Hosted CI and external
telemetry ingestion remain unverified.
