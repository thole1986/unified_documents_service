# Phase 06 UI verification

The requested React, TypeScript, Tailwind and Vite frontend lives in
`frontend/`. The search form, document list, result states and provider
summary are separate components. The search hook controls request cancellation
and ignores late completions. The frontend displays metadata in the order
returned by the backend. Local Vite proxies requests through its own origin
to the fixed backend loopback address. See the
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

## Browser demo pending

The browser control host and native pipe were unavailable in this session.
Component tests ran in jsdom. Visual layout, real browser keyboard navigation
and the end-to-end browser gate remain unverified. Hosted CI is also unverified.

Follow the [README](../../README.md) to start the stack. Select **Try demo VIN**
and confirm the four ordered rows show both source labels. Enter
`1HGCM82633A004353` for a complete empty result. With one synthetic mock in
`unavailable` mode, repeat both VINs and verify a partial warning appears even
with zero documents. With both mocks unavailable, verify the unavailable
message. Check keyboard focus and the layout at a narrow viewport.
