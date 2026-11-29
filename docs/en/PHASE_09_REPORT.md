# Phase 09 — Submission evidence

Verified on 2026-11-29 (Asia/Saigon). Backend submission work is implemented,
pending review. The full phase gate is incomplete because Phase 06 UI is absent.
No browser demo, final committed clean-checkout verification, hosted CI success,
external telemetry ingestion or individual ADR approval is claimed.

## Changes and decisions

- Default compose.yaml now includes both independent synthetic mocks; backend
  alone previously referenced nonexistent container DNS peers. Only backend is
  exposed on loopback. No runtime dependencies or infrastructure were added.
- README now gives fresh-checkout startup, VINs, API outcomes, dev/test fault
  demo, checks, cleanup, assumptions and troubleshooting.
- scripts/submission_demo.py asserts HTTP status, outcome, provider identity,
  successful provider count, source-labelled documents and empty synthetic data.
  Its outage mode asserts Sales CIRCUIT_OPEN after six searches.
- tests/test_submission_demo.py covers empty outcome combinations and rejection
  of HTTP 500 with a success body, missing provider and wrong document count.
- SYSTEM_DESIGN.md and all ADRs now distinguish actual backend behavior from
  planned UI and record implementation evidence without fabricating approval.
  PLAN.md and GENAI_USAGE.md record the remaining submission gates.

The user requested Phase 09. These are AI-assisted implementation decisions
awaiting review; that request is not recorded as individual ADR acceptance.

## Actual commands and results

Initial git status was clean. To avoid the known Windows cache traversal issue,
the verification used a new source snapshot from tracked HEAD, overlaid only
with the candidate compose.yaml. Runtime Python source was unchanged by Phase 09.
This is evidence of reproducible source-only startup, not a checkout of a final
commit containing every Phase 09 change. No commit was requested or created.

```powershell
git archive --format=zip --output=.submission.zip HEAD
Expand-Archive -LiteralPath .submission.zip -DestinationPath .submission-checkout
Copy-Item -LiteralPath compose.yaml -Destination .submission-checkout/compose.yaml -Force
docker compose -p uds-submission-review --project-directory .submission-checkout up -d --build
.venv\Scripts\python.exe -m scripts.submission_demo
```

Docker Linux Engine 29.9.3 built three images from that source snapshot and
started backend/Sales/Service on an isolated network. Normal search returned
COMPLETE with four source-labelled documents; empty returned COMPLETE/zero;
invalid VIN returned 422. Helper exited 0.

```powershell
$env:SALES_MOCK_MODE = 'flaky'
docker compose -p uds-submission-review --project-directory .submission-checkout up -d --no-deps --force-recreate sales
.venv\Scripts\python.exe -m scripts.submission_demo
```

Helper exited 0, COMPLETE. Backend metrics showed one Sales
PROVIDER_HTTP_ERROR attempt and documents_provider_retries_total for SALES = 1;
both providers remained successful. Metrics were read from local `/metrics`.

```powershell
$env:SALES_MOCK_MODE = 'unavailable'
docker compose -p uds-submission-review --project-directory .submission-checkout up -d --no-deps --force-recreate sales
.venv\Scripts\python.exe -m scripts.submission_demo --expected PARTIAL --sales-open
$env:SALES_MOCK_MODE = 'normal'
docker compose -p uds-submission-review --project-directory .submission-checkout up -d --no-deps --force-recreate sales
```

Outage helper exited 0 with PARTIAL and Sales CIRCUIT_OPEN; empty remained
PARTIAL rather than complete. After documentation work allowed cooldown to
elapse, the normal helper exited 0 with COMPLETE again. Backend was never
restarted across outage and recovery. Recovery latency was not measured.
The README uses an explicit 31-second manual cooldown wait for reproduction.

```powershell
.venv\Scripts\python.exe -m scripts.submission_demo
docker compose -p uds-submission-review --project-directory .submission-checkout down
```

Temporary containers/network were removed. Existing unrelated Redis was untouched.
Docker required engine access outside the restricted sandbox; initial sandbox
engine access failed, then approved engine access succeeded. Build layers reused
cached dependency installation; this was not an offline or uncached build test.

Local quality commands:

- `.venv\Scripts\python.exe -m pytest -q`: 57 passed, existing Starlette TestClient deprecation warning.
- `.venv\Scripts\python.exe -m ruff check .`: passed.
- `.venv\Scripts\python.exe -m ruff format --check .`: 31 files already formatted.
- `.venv\Scripts\python.exe -m mypy app mock-services observability tests scripts`: passed, 31 source files.
- `.venv\Scripts\python.exe -m pip check`: failed because this uv-created virtualenv has no pip module.
- `uv --cache-dir .uv-cache pip check`: passed, 41 installed packages compatible.
- `docker compose config --quiet`: passed; sandbox Docker config-read warnings do not constitute engine verification.

## Requirement evidence and limitations

| Requirement | Evidence | Remaining gap |
|---|---|---|
| Consolidated source-labelled documents | Normal network demo; test_search.py mapping/sorting tests | UI absent |
| Independent APIs called concurrently | Event-barrier overlap test in test_search.py | No browser walkthrough |
| VIN validation and explicit outcomes | Backend tests; normal/empty/invalid/partial network demos | New helper does not independently prove zero upstream calls on invalid VIN; existing test does |
| Retry, isolation and breaker recovery | Network retry metric and open/recovery demos; test_resilience.py concurrency/cancellation tests | No production capacity or HA claim |
| Reproducible submission | Source-only snapshot build without private services | Final committed clean checkout not run |
| Logs/metrics/traces | Existing redaction/propagation tests; local metrics read | External ingestion unverified |

No UI implementation is included in this phase. The original challenge and
AGENTS.md UI acceptance criteria therefore remain unmet. Hosted CI has not run
in this session. ADR approval history remains unrecorded. Security assumptions
remain synthetic metadata, local demo without auth, one worker and process-local
breaker state; no production deployment was made.

Next review: review this backend submission change, then explicitly schedule
Phase 06 UI and browser validation. After committing the approved changes, repeat
the README from a clean checkout and finish the Phase 08/09 gates.
