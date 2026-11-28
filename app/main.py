from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from os import getenv
from uuid import uuid4
import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.api.documents import router
from app.application.search import SearchDocuments
from app.core.telemetry import Metrics, tracing
from app.domain.documents import Source
from app.infrastructure.http_provider import HttpProvider
from app.infrastructure.resilience import ResilienceSettings, ResilientProvider


@dataclass(frozen=True)
class Settings:
    name: str = "Unified Document Viewer"
    sales_url: str = "http://127.0.0.1:8001"
    service_url: str = "http://127.0.0.1:8002"
    resilience: ResilienceSettings = ResilienceSettings()


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings(
        getenv("APP_NAME", Settings.name),
        getenv("SALES_URL", Settings.sales_url),
        getenv("SERVICE_URL", Settings.service_url),
    )

    metrics = Metrics()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        timeout = httpx.Timeout(connect=0.3, read=0.8, write=0.5, pool=0.2)
        limits = httpx.Limits(max_connections=config.resilience.concurrency)
        async with (
            tracing("unified-documents-backend") as tracer,
            httpx.AsyncClient(
                base_url=config.sales_url,
                trust_env=False,
                timeout=timeout,
                limits=limits,
            ) as sales,
            httpx.AsyncClient(
                base_url=config.service_url,
                trust_env=False,
                timeout=timeout,
                limits=limits,
            ) as service,
        ):
            app.state.tracer = tracer
            app.state.search = SearchDocuments(
                ResilientProvider(
                    HttpProvider(Source.SALES, sales),
                    config.resilience,
                    tracer,
                    metrics,
                ),
                ResilientProvider(
                    HttpProvider(Source.SERVICE, service),
                    config.resilience,
                    tracer,
                    metrics,
                ),
                timeout=config.resilience.overall_timeout,
            )
            app.state.ready = True
            try:
                yield
            finally:
                app.state.ready = False
                del app.state.search

    app = FastAPI(title=config.name, lifespan=lifespan)
    app.include_router(router)
    app.state.metrics = metrics
    app.state.ready = False

    @app.middleware("http")
    async def correlate(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(Exception)
    async def internal_error(request: Request, _error: Exception) -> JSONResponse:
        request_id = request.state.request_id
        return JSONResponse(
            {"error": "INTERNAL_ERROR", "request_id": request_id},
            status_code=500,
            headers={"X-Request-ID": request_id},
        )

    @app.get("/metrics", include_in_schema=False)
    async def scrape_metrics() -> Response:
        return Response(
            generate_latest(metrics.registry),
            headers={"Content-Type": CONTENT_TYPE_LATEST},
        )

    @app.get("/health/live")
    async def live() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready")
    async def ready() -> JSONResponse:
        if app.state.ready:
            return JSONResponse({"status": "ready"})
        return JSONResponse({"status": "not_ready"}, status_code=503)

    return app


app = create_app()
