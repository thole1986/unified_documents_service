from asyncio import sleep
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from re import fullmatch
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from opentelemetry.trace import SpanKind, Tracer
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

from observability.telemetry import event, request_id, tracing

Provider = Literal["sales", "service"]
DEMO_VIN = "1HGCM82633A004352"
MODES = {
    "normal",
    "empty",
    "slow",
    "unavailable",
    "flaky",
    "rate_limited",
    "invalid_schema",
}


def payload(provider: Provider, vin: str, empty: bool) -> dict[str, object]:
    rows = []
    if not empty and vin == DEMO_VIN:
        if provider == "sales":
            rows = [
                {
                    "documentId": "001",
                    "documentType": "INVOICE",
                    "documentName": "Sales Invoice",
                    "createdAt": "2026-09-15T08:00:00Z",
                },
                {
                    "documentId": "002",
                    "documentType": "CONTRACT",
                    "documentName": "Sales Contract",
                    "createdAt": "2026-09-10T08:00:00Z",
                },
            ]
        else:
            rows = [
                {
                    "id": "001",
                    "category": "MAINTENANCE",
                    "title": "Maintenance Report",
                    "created_date": "2026-11-20T09:00:00Z",
                },
                {
                    "id": "002",
                    "category": "MAINTENANCE",
                    "title": "Inspection Report",
                    "created_date": "2026-10-01T09:00:00Z",
                },
            ]
    if provider == "sales":
        return {"vehicleVin": vin, "salesDocuments": rows}
    return {"vin": vin, "records": rows}


def create_mock(provider: Provider) -> FastAPI:
    mode = getenv("MOCK_MODE", "normal")
    environment = getenv("MOCK_ENV", "")
    if mode not in MODES or (mode != "normal" and environment not in {"dev", "test"}):
        raise ValueError("Invalid mock mode or fault injection outside dev/test")
    calls = 0

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        nonlocal calls
        calls = 0
        async with tracing(f"unified-documents-{provider}") as tracer:
            _app.state.tracer = tracer
            yield

    app = FastAPI(title=f"Mock {provider.title()} API", lifespan=lifespan)

    @app.get(f"/{provider}/v1/vehicles/{{vin}}/documents")
    async def documents(vin: str, request: Request) -> JSONResponse:
        tracer: Tracer = request.app.state.tracer
        carrier = {"traceparent": request.headers.get("traceparent", "")}
        context = TraceContextTextMapPropagator().extract(carrier)
        raw_id = request.headers.get("x-request-id", "")
        token = request_id.set(raw_id if fullmatch("[0-9a-f]{32}", raw_id) else "")
        try:
            with tracer.start_as_current_span(
                "mock.documents",
                context=context,
                kind=SpanKind.SERVER,
                record_exception=False,
                set_status_on_exception=False,
            ):
                event(
                    "mock_documents", f"unified-documents-{provider}", provider=provider
                )
                return await respond(vin)
        finally:
            request_id.reset(token)

    async def respond(vin: str) -> JSONResponse:
        nonlocal calls
        calls += 1
        if mode == "slow":
            await sleep(1.5)
        if mode == "unavailable" or (mode == "flaky" and calls == 1):
            raise HTTPException(503, "Mock upstream unavailable")
        if mode == "rate_limited":
            raise HTTPException(429, "Mock rate limit", headers={"Retry-After": "1"})
        if mode == "invalid_schema":
            return JSONResponse({"unexpected": True})
        return JSONResponse(payload(provider, vin, mode == "empty"))

    return app
