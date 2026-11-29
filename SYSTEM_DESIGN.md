# Unified Document Viewer — System Design

Keyloop Scenario D | Operate | v1.2 | Backend and UI verified locally | ADR review pending

## 1. Scope and requirements
A dealership employee enters a VIN in one UI and sees a consolidated list of documents from two independent mocked dealership APIs, with the source clearly identified. Both requests must execute concurrently. The initial scope is document metadata, not PDF storage or download. Use synthetic data only. Partial results, resilience and telemetry are proposed enhancements, not explicit challenge requirements.

## 2. Architecture
```mermaid
flowchart TD
 UI[React VIN search UI] --> API[FastAPI router]
 API --> AGG[Document aggregator]
 AGG --> SP[Sales provider port and adapter]
 AGG --> VP[Service provider port and adapter]
 SP --> SR[Sales resilience policy and HTTPX pool]
 VP --> VR[Service resilience policy and HTTPX pool]
 SR --> S[Mock Sales API]
 VR --> V[Mock Service API]
 API -.-> O[Logs / Prometheus / OpenTelemetry]
 SR -.-> O
 VR -.-> O
```

| Component | Responsibility |
|---|---|
| UI | VIN search, consolidated list, source labels, loading/empty/partial/error states |
| Router | Validation, dependency injection, HTTP response mapping |
| Aggregator | Concurrent provider calls, merge, deterministic sorting, outcome classification |
| Provider port | Async fetch_documents(vin) contract independent of HTTP |
| Adapters | External request, schema validation, canonical mapping |
| Resilience | Per-provider deadline, breaker, retry, bulkhead and attempt timeout |
| Mock APIs | Independent schemas, deterministic fixtures and test-only fault injection |
| Bootstrap | Lifespan-owned clients, policies and dependency wiring |

## 3. Data flow
```mermaid
sequenceDiagram
 participant U as UI
 participant A as Aggregator
 participant S as Sales
 participant V as Service
 U->>A: GET documents by VIN
 Note over A: Normalize and validate VIN
 par Sales branch
 A->>S: GET sales documents
 S-->>A: Documents or typed failure
 and Service branch
 A->>V: GET service documents
 V-->>A: Documents or typed failure
 end
 Note over A: Normalize, merge, sort, classify
 A-->>U: Documents and provider outcomes
```
Use asyncio.gather with wrappers that convert expected provider failures into typed results. Unexpected programming errors propagate as HTTP 500; cancel and await outstanding tasks on failure or cancellation. Use an absolute monotonic deadline, preserve completed results at the deadline, and cancel pending tasks. Never swallow CancelledError.

## 4. API contract
GET /api/v1/vehicles/{vin}/documents. Trim and uppercase VIN, then require ASCII `[A-HJ-NPR-Z0-9]{17}`. No check-digit validation in MVP. Invalid VIN returns 422 without upstream calls. Mock unknown VIN returns 200 with an empty list; do not silently interpret arbitrary upstream 404 as empty.

Sales: GET /sales/v1/vehicles/{vin}/documents
```json
{"vehicleVin":"1HGCM82633A004352","salesDocuments":[{"documentId":"001","documentType":"INVOICE","documentName":"Sales Invoice","createdAt":"2026-09-15T08:00:00Z"}]}
```
Service: GET /service/v1/vehicles/{vin}/documents
```json
{"vin":"1HGCM82633A004352","records":[{"id":"001","category":"MAINTENANCE","title":"Maintenance Report","created_date":"2026-11-20T09:00:00Z"}]}
```
Canonical response example:
```json
{"vin":"1HGCM82633A004352","status":"PARTIAL","total":1,"documents":[{"id":"sales:001","external_id":"001","vin":"1HGCM82633A004352","title":"Sales Invoice","document_type":"INVOICE","source":"SALES","created_at":"2026-09-15T08:00:00Z"}],"providers":[{"source":"SALES","status":"SUCCESS","document_count":1,"latency_ms":120,"error_code":null},{"source":"SERVICE","status":"TIMEOUT","document_count":null,"latency_ms":2500,"error_code":"PROVIDER_TIMEOUT"}],"request_id":"example-request"}
```
Canonical types: source SALES/SERVICE; document_type known enum with OTHER fallback; UTC timezone-aware timestamps; source-qualified ID unique within search. Validate returned VIN against request; reject mismatched or malformed provider payload. Deduplicate identical records within a source; conflicting duplicate IDs fail that provider. Sort by created_at descending, then ID ascending. Provider order fixed SALES then SERVICE. Limit response size and document count (proposed 1 MiB and 1000 per provider); reject oversized payload, do not silently truncate.

| Outcome | HTTP | Body status |
|---|---|---|
| Both succeed, including empty | 200 | COMPLETE |
| Exactly one succeeds, including empty | 200 | PARTIAL |
| Neither succeeds | 503 | UNAVAILABLE |
| Invalid VIN | 422 | Validation error |
| Unexpected internal error | 500 | Sanitized error |

Provider statuses SUCCESS, EMPTY, TIMEOUT, FAILED, CIRCUIT_OPEN, OVERLOADED. Failed counts are null, not zero. 503 uses same aggregation envelope. No HTTP 206. Cache-Control: no-store. UI must never present PARTIAL as a complete search.

## 5. Technology choices
Python 3.12, FastAPI/Uvicorn for async REST and OpenAPI; Pydantic v2 for contracts and dataclass/environment settings for config; HTTPX for pooled async I/O; Tenacity AsyncRetrying for bounded retry; loop-local generation-ticket breaker (aiobreaker evaluated but not adopted; ADR-005); asyncio for deadlines and isolation; structlog for JSON logs; prometheus-client for metrics; OpenTelemetry for traces; pytest/pytest-asyncio/respx for tests; Ruff and type checking for quality; React/TypeScript/Vite for minimal UI; Docker Compose for reproducibility. Pin tested dependencies. No database, Redis, Celery or Kafka: read-only synchronous aggregation does not require persistence or background jobs.

## 6. Resilience design
Policy order: overall deadline > provider deadline > breaker around logical call > Tenacity > per-attempt bulkhead > HTTP attempt. Independent policies and HTTPX clients per provider, created once in lifespan and closed at shutdown.

| Setting | Initial proposal |
|---|---|
| Overall aggregation deadline | 3s |
| Provider deadline | 2.5s |
| Hard attempt timeout | 1s |
| HTTPX connect/read/write/pool | 0.3/0.8/0.5/0.2s |
| Attempts | 3 maximum including initial |
| Backoff | random exponential, multiplier 0.1s, cap 0.5s |
| Breaker | 5 consecutive counted logical failures, 30s cooldown |
| Half-open | one concurrent probe, one attempt |
| Bulkhead | 10 concurrent attempts/provider, 100ms acquisition limit |

Retry only transient connect/read failures, attempt timeout, 502/503/504. Do not retry 400/401/403/404, schema errors, pool saturation, cancellation or open circuit. MVP does not retry 429; future support must honor Retry-After within budget. Before each attempt and sleep check remaining deadline; three attempts are a ceiling, not a guarantee. Release semaphore before backoff. Bound body reading within attempt timeout. No retry at another layer.

Count exhausted transient failures, upstream 5xx, invalid contracts and provider deadline expiry as breaker failures; exclude local overload, cancellation, 4xx and open-circuit rejection. Ensure provider deadline expiry is explicitly reported to breaker even when outer timeout cancels inner work; avoid double counting. Success resets consecutive failure count; excluded outcomes do not imply recovery. Verify library behavior; if incompatible, implement a small tested async policy with synchronous no-await state transitions on one owning event loop, monotonic clock and generation tokens to prevent stale in-flight results closing a newer circuit. Never hold state lock during network I/O. Half-open cancellation releases probe reservation without claiming recovery. Per-process state is intentional; start with one worker.

## 7. Observability
JSON logs: event, service, request_id, trace_id, provider, attempt, outcome, duration_ms, circuit_state. Redact VIN in paths, payloads, tokens and document titles; configure access logs and tracing URL attributes accordingly. Generate bounded request IDs, propagate W3C trace context to mocks. Instrument inbound request, aggregation, logical provider call and individual attempts. Prometheus counters for search outcomes, attempts, retries, timeouts, rejections; histograms for request/provider latency; gauges for inflight attempts and circuit state. Labels only bounded provider/outcome/route template. Dashboard shows P95, partial ratio, errors and breaker state. Optional Compose overrides connect to an existing external Prometheus/Grafana/Elastic APM stack; they do not provision it. Liveness checks process; readiness checks startup resources, not upstream availability.

## 8. Security and deployment
Local synthetic-data demo only; no production authentication claim. Production requires OAuth2/JWT verification, tenant and vehicle-level authorization, TLS, secret management and authorized document retrieval. Fixed configured upstream URLs, no user-controlled destinations, redirects disabled, bounded payloads, sanitized errors, restrictive CORS or same-origin proxy. Mock fault controls internal and disabled outside dev/test. Default Docker Compose runs the static React frontend, backend and two mocks. Ports 5173 and 8000 bind to loopback. Nginx serves the built UI and proxies same-origin API requests to a fixed backend destination. Proxy access and request error logging are disabled to keep VINs out of logs. Optional external observability overrides are available. No public deployment until auth and access controls are implemented.

## 9. Validation and targets
Proposed P95 <500ms with both mocks responding within 250ms under a documented light load; aggregation deadline 3s plus bounded response overhead. These are unmeasured targets. Tests cover VIN, mapping, duplicate IDs, deterministic sorting, concurrency via synchronization barriers, empty/partial/unavailable, retry classification and budget, cancellation, breaker recovery and concurrent probes, bulkhead isolation, schema errors, telemetry redaction, UI states and Compose smoke test. Record actual environment, sample size, throughput, P95 and failures. Do not claim performance before measuring.

## 10. GenAI usage
ChatGPT assisted requirement decomposition, architecture alternatives, resilience design, contracts, diagrams, test cases and ADR drafting in this conversation. Individual ADR approvals remain unrecorded. Backend implementation, tests and measured network benchmarks are documented in the Phase 08 and Phase 09 reports. Phase 09 includes headless Edge verification. See GENAI_USAGE.md for evidence and validation plan.

## 11. Risks and open decisions
Confirm metadata-only scope, frontend choice, authentication expectations, provider contracts and performance targets. In-memory breakers differ across replicas; no cache means no stale fallback. Retries amplify load; strict deadlines and bulkheads mitigate but do not eliminate risk. Prioritize core requirements before optional observability infrastructure. See docs/en/adr/README.md.

## 12. Submission implementation reconciliation (2026-11-29)

Phase 09 reconciles this design with the backend implementation. Source-labelled metadata, concurrent aggregation, outcome mapping and resilience are covered by tests. Settings use dataclasses; resilience defaults are code-configured, not environment-configurable. Bulkheads allow ten active attempts and ten queued waiters per provider. Source is a string in the domain/port; the two HTTP adapters register SALES and SERVICE. Payload limits are implemented as 1 MiB and 1000 documents per provider. The implemented breaker uses synchronous no-await transitions, not a lock. React, TypeScript and Vite are implemented, with Nginx serving the Compose build. See docs/en/PHASE_09_REPORT.md for submission evidence and open gates.

## 13. Phase 06 UI implementation (2026-11-29)

The React, TypeScript and Tailwind client runs on Vite with a fixed same-origin
proxy to the backend loopback port. It preserves document ordering and source
identity, and visibly distinguishes partial empty results from complete empty
results. See [Phase 06 report](docs/en/PHASE_06_REPORT.md) for verification and
the remaining browser demo gate.
