from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager

import httpx
from fastapi import FastAPI

from app.application.search import Provider, SearchDocuments
from app.core.config import Settings
from app.domain.documents import Source
from app.infrastructure.http_provider import HttpProvider
from app.infrastructure.resilience import ResilientProvider
from observability.telemetry import Metrics, tracing

ProviderFactory = Callable[[httpx.AsyncClient], Provider]


def make_lifespan(
    config: Settings,
    metrics: Metrics,
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    registrations: tuple[tuple[str, ProviderFactory], ...] = (
        (config.sales_url, lambda client: HttpProvider(Source.SALES, client)),
        (config.service_url, lambda client: HttpProvider(Source.SERVICE, client)),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        timeout = httpx.Timeout(connect=0.3, read=0.8, write=0.5, pool=0.2)
        limits = httpx.Limits(max_connections=config.resilience.concurrency)
        async with AsyncExitStack() as stack:
            tracer = await stack.enter_async_context(
                tracing("unified-documents-backend")
            )
            providers: list[Provider] = []
            for url, factory in registrations:
                client = await stack.enter_async_context(
                    httpx.AsyncClient(
                        base_url=url,
                        trust_env=False,
                        timeout=timeout,
                        limits=limits,
                    )
                )
                providers.append(
                    ResilientProvider(
                        factory(client),
                        config.resilience,
                        tracer,
                        metrics,
                    )
                )
            app.state.search = SearchDocuments(
                providers,
                timeout=config.resilience.overall_timeout,
            )
            app.state.tracer = tracer
            app.state.ready = True
            try:
                yield
            finally:
                app.state.ready = False
                del app.state.search
                del app.state.tracer

    return lifespan
