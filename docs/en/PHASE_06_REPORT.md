# Phase 06 UI verification

The requested React, TypeScript, Tailwind and Vite frontend lives in
`frontend/`. The search form, document list, result states and provider
summary are separate components. The search hook controls request cancellation
and ignores late completions. The frontend displays metadata in the order
returned by the backend. Local Vite proxies requests through its own origin
to the fixed backend loopback address. Default Compose serves the built UI
through Nginx and forwards the same API path to the backend container. See the
[Vite proxy reference](https://vite.dev/config/server-options.html#server-proxy)
and [Tailwind Vite setup](https://tailwindcss.com/docs/installation/using-vite).

## Checks run locally

| Command | Result |
| --- | --- |
| `npm install` and `npm ls --depth=0` | Dependency tree resolved on Node.js 24.21.0. |
| `npm test` | 21 passed. Covers keyboard submission, input validation, document order and sources, loading, empty and partial results, 503, error messages, cancellation and out-of-order responses. |
| `npm run build` | TypeScript and Vite build passed. |
| `npm run lint` and `npm run format:check` | Passed. |
| `npm run dev` with three local Uvicorn processes | HTTP 200 for the page. Requests through Vite returned four documents across both sources for the demo VIN and zero for the empty VIN, both COMPLETE. |
| Loopback proxy request after stopping the test backend | HTTP 502. The Vite error log showed `/api` without the VIN or query string. |
| `.venv/Scripts/python.exe -m pytest -q` | 57 passed with the existing Starlette TestClient deprecation warning. |
| Ruff check, Ruff format check and mypy | Passed. Mypy checked 31 Python source files. |

## Browser demo in Phase 09

The Phase 06 session used jsdom and HTTP checks. Phase 09 exercised the
Compose build in headless Edge. See the [Phase 09 report](PHASE_09_REPORT.md)
for browser results and remaining limitations.

The [MVP guide](MVP_GUIDE.md) lists the demo inputs and expected states. The
component tests exercise keyboard input and the case where an older request
finishes after a newer one even if the transport ignores abort. The browser
smoke exercised the built app with both mocks. Manual layout and assistive
technology checks remain outside the recorded evidence.
