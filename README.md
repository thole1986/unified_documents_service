# Unified Document Viewer

React document viewer and async FastAPI backend for synthetic vehicle document
metadata from independent Sales and Service APIs. The local demo omits
authentication. Use synthetic data only.

## Run from a fresh checkout

Install Docker Desktop with Linux containers. From the repository root:

```powershell
docker compose up --build
```

Backend and both mocks start without `.env`, private services or an external
telemetry stack. Only backend `127.0.0.1:8000` is published. In another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health/ready
Invoke-RestMethod http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004352/documents
Invoke-RestMethod http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004353/documents
```

To open the UI, install Node.js 24 and run these commands in another terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open [the document viewer](http://127.0.0.1:5173/) and select **Try demo VIN**
for four documents, or search for `1HGCM82633A004353` for a successful empty
result. Vite proxies the same-origin `/api` requests to the backend on
`127.0.0.1:8000`. The backend can run in Compose or via the host commands below.
See the [Phase 06 report](docs/en/PHASE_06_REPORT.md) for verification.

[OpenAPI](http://127.0.0.1:8000/docs) supports interactive requests. The first VIN
returns COMPLETE/200 with four documents (two per source); the second returns
COMPLETE/200 with zero. Invalid VIN returns 422. One successful provider,
including empty, returns PARTIAL/200; neither returns UNAVAILABLE/503.
PowerShell raises on 422/503; inspect error responses in OpenAPI. Documents are
sorted newest first, then ID ascending. Scope is metadata, without storage or download.

## Checks and fault demonstration

Install Python 3.12 and uv for host checks:

```powershell
uv venv --python 3.12
uv pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy app mock-services observability tests scripts
uv pip check
.venv\Scripts\python.exe -m scripts.submission_demo
```

Against the running stack, demonstrate retry, partial outage, breaker and recovery:

```powershell
$env:SALES_MOCK_MODE = 'flaky'
docker compose up -d --no-deps --force-recreate sales
.venv\Scripts\python.exe -m scripts.submission_demo
# /metrics: documents_provider_retries_total{provider="SALES"} increases by one.

$env:SALES_MOCK_MODE = 'unavailable'
docker compose up -d --no-deps --force-recreate sales
.venv\Scripts\python.exe -m scripts.submission_demo --expected PARTIAL --sales-open

$env:SALES_MOCK_MODE = 'normal'
docker compose up -d --no-deps --force-recreate sales
Start-Sleep -Seconds 31
.venv\Scripts\python.exe -m scripts.submission_demo
Remove-Item Env:SALES_MOCK_MODE
docker compose down
```

Wait for each recreated mock to finish startup before requesting. Keep the backend
running across outage/recovery to preserve breaker state. The helper rejects wrong
HTTP status, outcome, source identity and synthetic counts. Six outage searches
exceed the five-failure threshold. Retry is evidenced by metrics/tests, not merely
successful output. Supported dev/test modes: normal, empty, slow, unavailable,
flaky, rate_limited, invalid_schema. Mock recreation resets request count. Fault
injection is synthetic dev/test only, with no public fault-control endpoint.

Separate container tests:

```powershell
docker compose -f compose.test.yaml --profile pytest run --build --rm tests
```

For host execution, run these in three terminals using the same virtualenv:

```powershell
.venv\Scripts\python.exe -m uvicorn sales:create_app --factory --app-dir mock-services --port 8001 --no-access-log
.venv\Scripts\python.exe -m uvicorn service:create_app --factory --app-dir mock-services --port 8002 --no-access-log
.venv\Scripts\python.exe -m uvicorn app.main:app --no-access-log
```

Host defaults use ports 8001/8002; Compose uses container DNS. See `.env.example`
for optional settings. Shell variables override `.env` in Compose. Resilience
settings are code-configured in `app/core/resilience_config.py`, not read from env.
One worker owns independent in-memory policies; no replica coordination or cache.

## Troubleshooting and evidence

- Docker pipe error: start Docker Desktop and use an account with engine access.
  Compose config validation alone does not prove engine access or startup.
- Port 8000 occupied: adjust loopback host port and helper `--url`, or stop your
  conflicting demo. Do not stop unrelated services.
- PARTIAL after Sales restoration: allow the 30-second cooldown to elapse.
- Old mock mode: clear shell variables/check `.env`, then recreate that mock;
  restart alone does not update container environment.
- Windows build-context cache permissions: use a fresh checkout without cache or
  virtualenv directories. Phase 09 used a Git archive plus candidate Compose change.

[Phase 09 report](docs/en/PHASE_09_REPORT.md) |
[Phase 08 measurements](docs/en/PHASE_08_REPORT.md) |
[Design](SYSTEM_DESIGN.md) | [Plan](PLAN.md) | [AI evidence](GENAI_USAGE.md)

Optional external telemetry: [integration guide](docs/vi/HUONG_DAN_TICH_HOP.md).
Default Compose does not provision that separately managed stack.
