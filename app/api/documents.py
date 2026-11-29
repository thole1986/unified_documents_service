import re
from time import monotonic
from typing import Annotated, cast

from fastapi import APIRouter, HTTPException, Path, Request, Response
from opentelemetry.trace import SpanKind, Tracer

from app.application.search import DocumentSearch, SearchResult
from observability.telemetry import Metrics, event, request_id

router = APIRouter()
VIN = re.compile(r"[A-HJ-NPR-Z0-9]{17}", re.ASCII)


@router.get(
    "/api/v1/vehicles/{vin}/documents",
    responses={503: {"model": SearchResult}, 422: {"description": "Invalid VIN"}},
)
async def documents(
    vin: Annotated[str, Path(examples=["1HGCM82633A004352"])],
    request: Request,
    response: Response,
) -> SearchResult:
    normalized = vin.strip().upper()
    if not vin.isascii() or not VIN.fullmatch(normalized):
        raise HTTPException(422, "Invalid VIN", headers={"Cache-Control": "no-store"})
    search = cast(DocumentSearch, request.app.state.search)
    tracer: Tracer = request.app.state.tracer
    metrics: Metrics = request.app.state.metrics
    token = request_id.set(request.state.request_id)
    start = monotonic()
    outcome = "ERROR"
    try:
        with tracer.start_as_current_span(
            "GET /api/v1/vehicles/{vin}/documents",
            kind=SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            try:
                result = await search.search(normalized, request.state.request_id)
                outcome = result.status
            finally:
                span.set_attribute("search.outcome", outcome)
                metrics.searches.labels(outcome).inc()
                metrics.latency.observe(monotonic() - start)
                event(
                    "search",
                    "unified-documents-backend",
                    outcome=outcome,
                    duration_ms=int((monotonic() - start) * 1000),
                )
    finally:
        request_id.reset(token)
    response.headers["Cache-Control"] = "no-store"
    if result.status == "UNAVAILABLE":
        response.status_code = 503
    return result
