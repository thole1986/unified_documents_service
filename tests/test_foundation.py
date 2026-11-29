from uuid import UUID

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_follows_lifespan() -> None:
    app = create_app(Settings("Test app"))
    assert app.title == "Test app"
    client = TestClient(app)
    assert client.get("/health/ready").status_code == 503
    with client:
        assert client.get("/health/live").json() == {"status": "ok"}
        assert client.get("/health/ready").json() == {"status": "ready"}
    assert client.get("/health/ready").status_code == 503


def test_internal_error_is_sanitized() -> None:
    app = create_app()

    @app.get("/test-error")
    async def fail() -> None:
        raise RuntimeError("private upstream detail")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-error", headers={"X-Request-ID": "untrusted"})
        other_id = client.get("/health/live").headers["X-Request-ID"]
    request_id = response.headers["X-Request-ID"]
    assert UUID(hex=request_id).version == 4
    assert request_id != other_id
    assert response.status_code == 500
    assert response.json() == {"error": "INTERNAL_ERROR", "request_id": request_id}
