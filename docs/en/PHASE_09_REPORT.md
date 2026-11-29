# Phase 09 submission verification

Verified locally on 2026-11-29 (Asia/Saigon) after the developer completed
Phase 06 in `1c0401b`. The local submission gate covers startup from a clean
checkout, browser search and observable resilience with synthetic mocks.
The changes are ready for developer review.

## What changed

Default Compose now builds and starts the React UI, FastAPI backend and two
independent mocks. The frontend image builds with locked npm dependencies on
Node 24.21.0. Nginx serves the static files and sends same-origin API requests
to the fixed backend service. The frontend and backend bind to loopback on
5173 and 8000. Mock ports stay internal. Nginx suppresses proxy path logs
because search URLs contain a VIN. The local demo uses synthetic metadata and
omits authentication. Fresh builds use public registries.

Prettier now preserves existing line endings, so format checks work on Windows
and Linux checkouts. The API behavior and frontend search logic are unchanged.
The README and design records describe the runnable submission. Individual ADR
approvals remain unrecorded.

## Evidence

| Check | Result |
| --- | --- |
| `python -m pytest -q` | 57 passed with the existing Starlette TestClient deprecation warning |
| `python -m ruff check .`, `python -m ruff format --check .`, `python -m mypy app mock-services observability tests scripts` | Passed, with 31 Python files checked by mypy |
| `uv --cache-dir .uv-cache pip check` | 41 installed packages compatible |
| `npm run lint`, `npm run format:check`, `npm test`, `npm run build` | Passed, including 21 frontend tests and the TypeScript/Vite build |
| `docker compose up -d --build` | Built and started four containers on Docker Linux Engine 29.9.3. Frontend ran `npm ci` and built in Linux. Backend build used cached dependency layers |
| `python -m scripts.submission_demo` | COMPLETE with four source-labelled documents, COMPLETE empty and 422 invalid VIN |
| Sales flaky, then the same helper and `GET /metrics` | COMPLETE and exactly one recorded Sales retry |
| Sales unavailable, then the helper with `--expected PARTIAL --sales-open` | PARTIAL with Service documents, then Sales CIRCUIT_OPEN |
| Both mocks unavailable, then the helper with `--expected UNAVAILABLE` | HTTP 503 and explicit UNAVAILABLE envelope |
| Restore both mocks, wait 31 seconds, rerun API and browser checks | COMPLETE recovered with backend breaker state kept across the outage |
| Headless Edge on the built Compose UI | Valid VIN showed four rows and both source labels. Empty VIN showed a successful empty result. Invalid input showed an accessible validation error. Slow Sales showed loading and the newer empty-VIN result stayed visible. Sales outage showed partial results and the warning with zero documents. Both mocks down showed the unavailable message |

The stronger stale response proof is the frontend test that completes the old
request late even when the transport ignores abort. Backend tests separately
prove provider overlap with an Event barrier, invalid VIN with zero upstream
calls, breaker admission and single-probe behavior, stale breaker completions,
isolation and permit cleanup. Existing telemetry tests cover request and trace
correlation and redaction. The browser smoke used programmatic interactions
with the real DOM and stack. A manual visual and assistive technology audit
was outside these checks.

The [MVP guide](MVP_GUIDE.md) maps demo scenarios to API and UI outcomes.
The fault sequence and URLs are in the [README](../../README.md). The first
Compose run used tracked sources from `1c0401b` with the four Phase 09 runtime
packaging files applied. Clean-checkout verification used an isolated local Git
commit of that runtime candidate (`58251e4`), cloned with `git clone --no-local`.
The checkout was clean before running Compose. The main repository history was
untouched. Build and smoke commands used separate Compose project names.
The clean checkout passed the API helper and the normal browser smoke. Both
temporary Compose projects were stopped and removed. Hosted CI and ingestion
by the optional external telemetry stack remain unverified. The benchmark
numbers come from the earlier Phase 08 runs. [Measurement report](PHASE_08_REPORT.md)
