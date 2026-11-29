# Unified Document Viewer

React document viewer and async FastAPI backend for synthetic vehicle document
metadata from independent Sales and Service APIs. The local demo omits
authentication. Use synthetic data only.

## Run from a fresh checkout

Install Docker Desktop with Linux containers. From the repository root:

```powershell
docker compose up --build
```

Open [the document viewer](http://127.0.0.1:5173/) and select **Try demo VIN**
for four documents, or search for `1HGCM82633A004353` for a successful empty
result. Compose builds the frontend and starts it with the backend and both
mocks. The demo needs public image and package registries for a fresh build.
Only the viewer (5173) and backend (8000) are published, both on loopback.
Nginx serves the built frontend and forwards same-origin `/api` calls.
In another terminal:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health/ready
Invoke-RestMethod http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004352/documents
Invoke-RestMethod http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004353/documents
```

For frontend development, stop the Compose frontend first to free port 5173.
With the backend running, install Node.js 24 and run:

```powershell
cd frontend
npm ci
npm run dev
```

Vite proxies `/api` to the host backend on `127.0.0.1:8000`.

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
# In the UI, search both VINs to see the partial warning with and without documents.

$env:SERVICE_MOCK_MODE = 'unavailable'
docker compose up -d --no-deps --force-recreate service
# In the UI, search the demo VIN to see that both sources are unavailable.

$env:SALES_MOCK_MODE = 'normal'
$env:SERVICE_MOCK_MODE = 'normal'
docker compose up -d --no-deps --force-recreate sales service
Start-Sleep -Seconds 31
.venv\Scripts\python.exe -m scripts.submission_demo
Remove-Item Env:SALES_MOCK_MODE, Env:SERVICE_MOCK_MODE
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
- Port 5173 or 8000 occupied: stop your conflicting local demo or change the
  relevant loopback host port. Pass `--url` to the API helper for a changed
  backend port.
- PARTIAL after Sales restoration: allow the 30-second cooldown to elapse.
- Old mock mode: clear shell variables/check `.env`, then recreate that mock;
  restart alone does not update container environment.
- Windows build-context cache permissions: build from a fresh checkout without
  local cache or virtualenv directories.

[Phase 09 report](docs/en/PHASE_09_REPORT.md) |
[Phase 08 measurements](docs/en/PHASE_08_REPORT.md) |
[Design](SYSTEM_DESIGN.md) | [Plan](PLAN.md) | [AI evidence](GENAI_USAGE.md)

Optional external telemetry: [integration guide](docs/vi/HUONG_DAN_TICH_HOP.md).
Default Compose does not provision that separately managed stack.
