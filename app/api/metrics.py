from fastapi import APIRouter, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from observability.telemetry import Metrics

router = APIRouter()


@router.get("/metrics", include_in_schema=False)
async def scrape_metrics(request: Request) -> Response:
    metrics: Metrics = request.app.state.metrics
    return Response(
        generate_latest(metrics.registry), headers={"Content-Type": CONTENT_TYPE_LATEST}
    )
