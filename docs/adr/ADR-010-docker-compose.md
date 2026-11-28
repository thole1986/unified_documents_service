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
Developer approval and implementation evidence pending.
