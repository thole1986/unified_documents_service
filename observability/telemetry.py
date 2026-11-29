import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from contextvars import ContextVar
from os import getenv

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

request_id: ContextVar[str] = ContextVar("request_id", default="")
logger = logging.getLogger("uvicorn.error")


def event(name: str, service: str, **fields: str | int) -> None:
    context = trace.get_current_span().get_span_context()
    logger.info(
        json.dumps(
            {
                "event": name,
                "service": service,
                "request_id": request_id.get(),
                "trace_id": f"{context.trace_id:032x}" if context.is_valid else "",
                **fields,
            }
        )
    )


@asynccontextmanager
async def tracing(service: str) -> AsyncIterator[trace.Tracer]:
    provider = TracerProvider(
        resource=Resource.create({"service.name": service}),
        shutdown_on_exit=False,
    )
    if endpoint := getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=3))
        )
    try:
        yield provider.get_tracer("unified-documents")
    finally:
        await asyncio.to_thread(provider.shutdown)


class Metrics:
    def __init__(self) -> None:
        self.registry = CollectorRegistry()
        self.searches = Counter(
            "documents_searches",
            "Search results",
            ["outcome"],
            registry=self.registry,
        )
        self.latency = Histogram(
            "documents_search_duration_seconds",
            "Search latency",
            registry=self.registry,
        )
        self.calls = Counter(
            "documents_provider_calls",
            "Logical provider calls",
            ["provider", "outcome"],
            registry=self.registry,
        )
        self.attempts = Counter(
            "documents_provider_attempts",
            "Upstream attempts",
            ["provider", "outcome"],
            registry=self.registry,
        )
        self.inflight = Gauge(
            "documents_provider_inflight",
            "Active upstream attempts",
            ["provider"],
            registry=self.registry,
        )
        self.breaker = Gauge(
            "documents_provider_breaker_state",
            "0 closed, 1 open, 2 half-open",
            ["provider"],
            registry=self.registry,
        )
        self.retries = Counter(
            "documents_provider_retries",
            "Scheduled retries",
            ["provider"],
            registry=self.registry,
        )
        self.provider_latency = Histogram(
            "documents_provider_duration_seconds",
            "Logical provider latency",
            ["provider"],
            registry=self.registry,
        )
