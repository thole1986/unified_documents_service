# Unified Document Viewer MVP guide

The viewer searches synthetic vehicle document metadata from two independent
upstreams. It combines available records, preserves their source and explains
when a source could not respond.

## Run and review

Run from the repository root with Docker Desktop using Linux containers.

```powershell
docker compose up --build
```

Open the viewer at `http://127.0.0.1:5173/`. The backend exposes OpenAPI at
`http://127.0.0.1:8000/docs`, health endpoints at `/health/live` and
`/health/ready`, and Prometheus metrics at `/metrics`. Readiness checks
backend initialization, so it can stay green during an upstream outage.
The mocks stay on the Compose network. Fresh builds use public registries.
Use synthetic data because this local demo omits authentication.

| Input or scenario | What to look for |
| --- | --- |
| **Try demo VIN** / `1HGCM82633A004352` | Four records, two from each source, newest first |
| `1HGCM82633A004353` | A complete search with zero records |
| `bad` | UI validation. A direct API request returns 422 before provider calls |
| One mock unavailable | A partial warning for both demo VINs, including when the healthy source has zero records |
| Both mocks unavailable | An unavailable message and an HTTP 503 search response |

The root README has the exact fault reproduction commands, development setup
and cleanup. [Runbook](../../README.md)

## Request path

The browser sends a same-origin request to Nginx, which forwards `/api/` to
the backend. The FastAPI route trims and uppercases ASCII VINs, then checks the
17-character format. The application starts a task per provider on the
same event loop and awaits the results. The bootstrap registers Sales and
Service with separate HTTPX clients and wraps each adapter in its own
resilience policy.

Each adapter validates its upstream's response, converts timestamps to UTC and
maps records to canonical metadata. IDs are source-qualified, for example
`sales:001` and `service:001`. Identical duplicates from the same source
collapse. Conflicting duplicates fail that provider. The application sorts by
`created_at` descending, then by ID ascending, and reports providers in
registration order. [System design](../../SYSTEM_DESIGN.md)

## Read the API response

```powershell
curl.exe -i http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004352/documents
```

`vin`, `status`, `total`, `documents`, `providers` and `request_id` form
the search envelope. Each provider entry gives its source, status, document
count, elapsed milliseconds and optional error code. A successful empty
provider has count zero. A failed provider has a null count.

| HTTP | Search status | Meaning for the two registered sources |
| --- | --- | --- |
| 200 | `COMPLETE` | Both succeeded, including empty responses |
| 200 | `PARTIAL` | Exactly one succeeded |
| 503 | `UNAVAILABLE` | Neither succeeded. The same envelope carries both failures |
| 422 | Validation error | VIN format is invalid |
| 500 | Sanitized error | An unexpected backend failure occurred |

## Follow a degraded search

An upstream 503 can trigger up to three total attempts within the provider
budget. A successful retry keeps the provider available in the result. When
Sales fails and Service succeeds, the UI shows Service data and an incomplete
result warning. Five counted failures in the same breaker generation open
that provider's circuit. The open circuit rejects subsequent calls before
HTTP. The first admitted call after cooldown probes the upstream once.
A successful probe restores normal admission. [Retry policy](adr/ADR-007-retry-and-timeout.md) · [Breaker](adr/ADR-005-circuit-breaker.md)

Use the result's request reference to find correlated backend and mock logs.
Metrics use bounded labels such as provider and outcome. A retry counter
tracks scheduled retries, an attempt counter tracks actual calls, and the
breaker gauge shows closed (0), open (1) or probe in progress (2).
[Observability](adr/ADR-009-observability.md)

## Verification and scope

- Phase 06 covers UI behavior and the out-of-order response guard.
  [UI report](PHASE_06_REPORT.md)
- Phase 08 records the network benchmark and its limits.
  [Measurement report](PHASE_08_REPORT.md)
- Phase 09 records the clean runtime checkout, browser smoke, API behavior
  and recovery after cooldown. [Submission report](PHASE_09_REPORT.md)

The MVP handles metadata only. Its resilience state lives within one process.
Hosted CI and optional external telemetry ingestion remain unverified in the
recorded submission. Production use requires a separate review of
authentication, authorization, TLS and multi-worker behavior.
