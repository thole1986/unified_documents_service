# ADR-009: Observability

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Structured logs, Prometheus metrics and OpenTelemetry traces; optional visualization stack.

## Alternatives
Logs only; simpler but less diagnostic context.

## Consequences and validation
Redact sensitive attributes; verify cardinality and trace propagation.

## Review
Individual developer ADR approval remains unrecorded. Implementation evidence follows; tests do not imply approval.

## Phase 09 implementation evidence (2026-11-29)

Structured logs, metrics and trace propagation are tested in tests/test_telemetry.py. Overrides connect to an existing external Elastic APM/Prometheus/Grafana stack. External ingestion remains unverified.
