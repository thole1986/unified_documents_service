# Phase 08 — Quality and measurement

Measured locally on 2026-11-29 (Asia/Saigon). Backend validation is implemented;
the full phase gate remains pending browser smoke and hosted CI. Phase 06 has
not been implemented. No production readiness claim is made.

## Changes and decisions

Added a bounded async load driver, an isolated Compose project on loopback port
18080, shutdown cleanup regression coverage and benchmark HTTP-error regression
coverage. CI now checks script types and installed dependency compatibility.
Runtime contracts, dependency pins and resilience settings are unchanged.
The developer requested Phase 08; these implementation choices are AI proposals
pending review, not approvals of the proposed ADRs.

## Reproduce

Use synthetic data only. The quality project is independent of the normal stack.
Run from the repository root with Docker Desktop and Python 3.12 installed:

```powershell
docker compose -f compose.quality.yaml up -d --build
.venv\Scripts\python.exe scripts/benchmark.py
docker compose -f compose.quality.yaml stop sales
.venv\Scripts\python.exe scripts/benchmark.py --expected PARTIAL
docker compose -f compose.quality.yaml start sales
Start-Sleep -Seconds 31
.venv\Scripts\python.exe scripts/benchmark.py
docker compose -f compose.quality.yaml down
```

Always run the final cleanup, including after a failed check. Do not restart the
backend between outage and recovery: its circuit state must survive. The 31s
wait covers the default 30s cooldown; it is a manual demo wait, not a policy test.
Only the isolated Sales container is stopped. No fault endpoint is exposed.

On this Windows workspace, Docker's root-context traversal failed with access
denied on `.pytest_cache` despite ignore rules. The actual successful build used
a source-only staging directory (not a clean-checkout verification):

```powershell
New-Item -ItemType Directory -Force .quality-context | Out-Null
Copy-Item -LiteralPath app,observability,mock-services -Destination .quality-context -Recurse -Force
Copy-Item -LiteralPath Dockerfile,requirements.txt,.dockerignore -Destination .quality-context -Force
$env:QUALITY_BUILD_CONTEXT = '.quality-context'
docker compose -f compose.quality.yaml up -d --build
```

Create or refresh the staging source before rebuilding; it is ignored by Git.
The normal build context defaults to the repository root.

## Method and measured results

Windows host client, Python 3.12 virtual environment; Docker Desktop 4.100.1,
Linux Docker Engine 29.9.3, Python 3.12.10-slim containers. HTTPX pooled client
uses loopback port forwarding to the backend, which calls both mocks across
the Compose network. No external telemetry stack was attached.

Each scenario is one short closed-loop run of 200 requests with five workers,
no think time. Readiness, invalid-VIN and empty-VIN preflights are excluded from
latency and throughput. These preflights can affect breaker state during outage.
P50/P95 use nearest rank. Latency includes receiving and checking JSON; throughput
uses total measured wall time. Unexpected errors include HTTP failures, transport
failures and responses inconsistent with the requested outcome/document sources.
Expected PARTIAL responses count as degraded outcomes, not unexpected errors.

| Scenario | Outcomes | Seconds | req/s | P50 ms | P95 ms | Max ms | Unexpected errors |
|---|---|---:|---:|---:|---:|---:|---:|
| Both normal | 200 COMPLETE | 1.075 | 185.99 | 25.93 | 31.78 | 59.93 | 0/200 |
| Sales stopped | 200 PARTIAL | 1.868 | 107.06 | 15.78 | 34.90 | 1177.01 | 0/200 |
| Sales restarted, cooldown elapsed | 200 COMPLETE | 0.988 | 202.38 | 23.81 | 28.33 | 46.39 | 0/200 |

Recovery was checked after other verification work allowed cooldown to elapse;
time to recovery was not measured. The backend was not restarted. The temporary
quality containers and network were removed after the measurements.
The normal-run proposed P95 <500ms target was met for this sample only. Fast
PARTIAL responses after circuit opening are not evidence of healthy-provider
performance. These short runs do not establish capacity, soak stability or
production SLOs. No artificial 250ms provider latency was configured.

## Commands and evidence

- `.venv\Scripts\python.exe -m pytest -q`: 53 passed; existing Starlette TestClient deprecation warning.
- `.venv\Scripts\python.exe -m ruff check .`: passed.
- `.venv\Scripts\python.exe -m ruff format --check .`: passed.
- `.venv\Scripts\python.exe -m mypy app mock-services observability tests scripts`: passed, 29 source files.
- `uv --cache-dir .uv-cache pip check`: 41 installed packages compatible. Default uv cache access failed; workspace cache succeeded.
- `docker compose -f compose.quality.yaml config --quiet`: passed.
- Container tests: copied `tests`, `scripts`, `Dockerfile.test`, its ignore file,
  `requirements-dev.txt`, and `pyproject.toml` into the same source staging
  context; `docker build -f .quality-context/Dockerfile.test -t unified-documents-quality-tests .quality-context`
  and `docker run --rm --network none unified-documents-quality-tests`: 53 passed,
  same warning. Docker build used cached dependency installation layers.
- All three benchmark invocations exited 0; results are recorded above.

Existing tests prove provider overlap with an Event barrier, use a fake monotonic
clock for breaker cooldown/stale results/probe cancellation and zero backoff for
retry-ceiling tests. Deadline and queue integration tests retain short real async
timeouts; they are not virtual-time proofs. New tests verify exceptional lifespan
cleanup and ensure the benchmark cannot treat HTTP 500 with a success body as a
successful request.

## Security and dependency review

All requirement entries remain exactly pinned. Compatibility was checked against
the installed environment and container suite; no upgrades were attempted. This
does not establish absence of dependency vulnerabilities: a CVE advisory scan
and transitive lock/hash verification remain unperformed.

`git ls-files` matching `.env`, `.pem`, `.key`, `credentials` found no tracked
matches. A filename-only `rg` scan for AWS access-key, GitHub-token and private-key
patterns found no matches outside Git, virtualenv, cache and staging directories
(exit 1 means no matches). This limited pattern scan is not a full secret audit
or history scan. It did not print file contents.

Reviewed existing fixed configured destinations, redirect rejection, VIN
validation with zero upstream calls, 1MiB/1000-document limits, strict payload
mapping, cancellation/permit cleanup and telemetry redaction tests. No new
runtime networking or production fault controls were added. Local demo omits
authentication and uses synthetic metadata. Production auth/authorization, TLS
and multi-worker breaker coordination remain outside scope.

## Unmet criteria and next review

- Browser smoke/loading/stale-search evidence requires Phase 06 UI.
- Hosted CI has not run in this session; local checks passing is not CI green.
- External Prometheus/Elastic ingestion remains unverified from Phase 07.
- No full security audit, soak test or clean-checkout submission demo was run.

Review this phase before proceeding. Phase 09 has not started.
