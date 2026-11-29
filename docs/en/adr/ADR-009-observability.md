# ADR-009: Observability

Status: Implemented in the local MVP. Formal ADR approval remains unrecorded.

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Structured logs, Prometheus metrics and OpenTelemetry traces; optional visualization stack.

## Alternatives
Logs only; simpler but less diagnostic context.

## Consequences and validation
Redact sensitive attributes; verify cardinality and trace propagation.

## Review
The evidence below records implementation and validation. Formal review is tracked separately.

## MVP implementation and evidence

The backend emits structured search and provider-call events, exposes `/metrics`, and uses distinct spans for a logical provider call and each HTTP attempt. `X-Request-ID` and W3C trace context link the backend and mocks without logging VINs or payloads. Metrics use bounded provider/outcome labels. External Compose overrides connect to a separately managed Elastic APM, Prometheus and Grafana stack. Its ingestion remains unverified. [Telemetry tests](../../../tests/test_telemetry.py) ? [Integration guide (Vietnamese)](../../vi/HUONG_DAN_TICH_HOP.md)
