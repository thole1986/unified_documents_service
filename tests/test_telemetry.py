import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from importlib import import_module

import httpx
import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Tracer

from app.application.search import SearchDocuments
from app.domain.documents import Source
from app.infrastructure.http_provider import HttpProvider
from app.infrastructure.resilience import ResilienceSettings, ResilientProvider
from app.main import create_app


def test_trace_correlation_metrics_and_redaction(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    exporter = InMemorySpanExporter()
    vin = "1HGCM82633A004352"

    @asynccontextmanager
    async def tracing(_service: str) -> AsyncIterator[Tracer]:
        provider = TracerProvider(shutdown_on_exit=False)
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        yield provider.get_tracer("test")

    monkeypatch.setattr("app.bootstrap.tracing", tracing)
    mock_api = import_module("mock_api")
    monkeypatch.setattr(mock_api, "tracing", tracing)
    monkeypatch.setenv("MOCK_MODE", "normal")
    sales = mock_api.create_mock("sales")
    service = mock_api.create_mock("service")
    backend = create_app()
    caplog.set_level(logging.INFO, logger="uvicorn.error")

    async def run() -> str:
        async with (
            backend.router.lifespan_context(backend),
            sales.router.lifespan_context(sales),
            service.router.lifespan_context(service),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=sales), base_url="http://sales"
            ) as a,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=service), base_url="http://service"
            ) as b,
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=backend), base_url="http://backend"
            ) as client,
        ):
            metrics = backend.state.metrics
            tracer = backend.state.tracer
            settings = ResilienceSettings()
            backend.state.search = SearchDocuments(
                [
                    ResilientProvider(
                        HttpProvider(Source.SALES, a), settings, tracer, metrics
                    ),
                    ResilientProvider(
                        HttpProvider(Source.SERVICE, b), settings, tracer, metrics
                    ),
                ]
            )
            response = await client.get(
                f"/api/v1/vehicles/{vin}/documents?secret=hidden-value"
            )
            assert response.json()["status"] == "COMPLETE"
            scraped = (await client.get("/metrics")).text
            assert 'documents_searches_total{outcome="COMPLETE"} 1.0' in scraped
            assert (
                'documents_provider_calls_total{outcome="SUCCESS",provider="SALES"} 1.0'
                in scraped
            )
            assert 'documents_provider_inflight{provider="SALES"} 0.0' in scraped
            assert 'documents_provider_breaker_state{provider="SALES"} 0.0' in scraped
            assert vin not in scraped
            return response.headers["X-Request-ID"]

    rid = asyncio.run(run())
    spans = exporter.get_finished_spans()
    assert len(spans) == 7
    assert all(span.context is not None for span in spans)
    trace_ids = {span.context.trace_id for span in spans if span.context}
    assert len(trace_ids) == 1
    attempts = {
        span.context.span_id
        for span in spans
        if span.name == "provider.attempt" and span.context
    }
    assert {
        span.parent.span_id
        for span in spans
        if span.name == "mock.documents" and span.parent
    } == attempts
    assert caplog.text.count(rid) == 5
    for sensitive in (vin, "hidden-value", "Sales Invoice"):
        assert sensitive not in caplog.text
        assert all(sensitive not in span.to_json() for span in spans)
