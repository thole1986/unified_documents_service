# ADR-010: Docker Compose

Status: Proposed

## Context
Keyloop Scenario D requires a maintainable, locally runnable unified document search over two independent mocked systems.

## Decision
Independent mock containers and local UI/backend; optional observability profile.

## Alternatives
Kubernetes or single process mocks.

## Consequences and validation
Easy reproducibility but no production HA; smoke test clean checkout.

## Review
Individual developer ADR approval remains unrecorded. Implementation evidence follows; tests do not imply approval.

## Phase 09 implementation evidence (2026-11-29)

Default compose.yaml now runs backend and two independent mocks with only backend exposed on loopback. UI remains absent. Snapshot build and backend demo evidence: docs/en/PHASE_09_REPORT.md.
