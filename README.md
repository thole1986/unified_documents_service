# Unified Document Viewer

Phase 2 provides backend health endpoints. The local demo omits authentication
and is intended for synthetic data only.

From PowerShell, reuse the existing Python 3.12 virtual environment, or create
one first with `uv venv --python 3.12`.

```powershell
uv pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check .
.venv\Scripts\python.exe -m ruff format --check .
.venv\Scripts\python.exe -m mypy app mock-services tests
.venv\Scripts\python.exe -m uvicorn app.main:app --no-access-log
```

In another terminal, check `Invoke-RestMethod http://127.0.0.1:8000/health/ready`.
For Docker, `docker compose up --build` starts only the backend. For the local mock demo, run `docker compose -f compose.yaml -f compose.test.yaml up --build`. Copy `.env.example` to `.env`
if you want to override the application name in Compose.


Run the two synthetic mock APIs in separate PowerShell terminals:

```powershell
.venv\Scripts\python.exe -m uvicorn sales:create_app --factory --app-dir mock-services --port 8001 --no-access-log
.venv\Scripts\python.exe -m uvicorn service:create_app --factory --app-dir mock-services --port 8002 --no-access-log
```

Try `/sales/v1/vehicles/1HGCM82633A004352/documents` or the corresponding
`/service/v1/vehicles/1HGCM82633A004352/documents` route. Use
`1HGCM82633A004353` for the empty result.

From a mock's terminal, set `$env:MOCK_ENV = "dev"` and
`$env:MOCK_MODE = "flaky"` before starting it. Supported modes are
`normal`, `empty`, `slow` (1.5s), `unavailable` (503), `flaky`
(first request 503, then normal), `rate_limited` (429), and
`invalid_schema` (200 with malformed payload). Restart the mock to
reset its request count. Compose runs both mocks on its internal network.

With both mocks running on ports 8001 and 8002 and the backend on port 8000:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/vehicles/1HGCM82633A004352/documents
```

The response reports COMPLETE, PARTIAL, or UNAVAILABLE (HTTP 503).
Set SALES_URL and SERVICE_URL in the backend environment to override the
default upstream origins when using other local ports.

The backend allows up to three attempts per provider, within 2.5 seconds
per provider and 3 seconds overall. Each provider has independent breaker
and bulkhead state. To demo retries, start Sales with MOCK_MODE set to
flaky in a dev/test process, then submit the demo VIN. The first Sales
attempt returns 503 and the backend can recover within the same search.

For the optional external observability stack, see the Vietnamese
[integration guide](docs/vi/HUONG_DAN_TICH_HOP.md).

Documentation: [English](docs/en/README.md) | [Tiếng Việt](docs/vi/README.md)

Phase 08 checks, isolated Docker benchmark commands and measured results:
[quality report](docs/en/PHASE_08_REPORT.md).
