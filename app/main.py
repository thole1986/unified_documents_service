from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api.documents import router
from app.api.metrics import router as metrics_router
from app.bootstrap import make_lifespan
from app.core.config import Settings
from observability.telemetry import Metrics


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings or Settings.from_env()
    metrics = Metrics()
    app = FastAPI(title=config.name, lifespan=make_lifespan(config, metrics))
    app.include_router(metrics_router)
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
