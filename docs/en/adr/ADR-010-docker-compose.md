# ADR-010: Docker Compose

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Independent mock containers, backend and a static UI served by Nginx. Nginx
proxies same-origin API calls to the backend. Telemetry uses optional Compose
overrides for an external stack.

## Alternatives
Kubernetes or single process mocks.

## Consequences and validation
Easy reproducibility but no production HA; smoke test clean checkout.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## Phase 09 implementation evidence (2026-11-29)

Default Compose runs frontend, backend and both mocks. The viewer and API bind
to loopback on ports 5173 and 8000. Mock ports stay internal. The frontend
image uses a locked npm install and serves built files, with API path logging
disabled to protect VINs. The backend health endpoints and API remain available
on port 8000. A clean checkout of the runtime candidate passed build, startup,
API smoke and browser smoke. [Compose](../../../compose.yaml) · [Proxy config](../../../frontend/nginx.conf) · [Phase 09 report](../PHASE_09_REPORT.md)
