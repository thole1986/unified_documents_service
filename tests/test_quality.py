import asyncio
import json

import httpx
import pytest

from app.core.config import Settings
from app.main import create_app
from scripts.benchmark import measure


def test_lifespan_closes_independent_clients(monkeypatch: pytest.MonkeyPatch) -> None:
    clients: list[httpx.AsyncClient] = []
    original = httpx.AsyncClient

    def capture(**kwargs: object) -> httpx.AsyncClient:
        # Preserve the real client so shutdown is tested, without network calls.
        client = original(**kwargs)  # type: ignore[arg-type]
        clients.append(client)
        return client

    monkeypatch.setattr("app.bootstrap.httpx.AsyncClient", capture)

    async def run() -> None:
        app = create_app(Settings())
        with pytest.raises(RuntimeError, match="synthetic failure"):
            async with app.router.lifespan_context(app):
                assert len(clients) == 2
                assert clients[0] is not clients[1]
                assert all(not client.is_closed for client in clients)
                raise RuntimeError("synthetic failure")
        assert all(client.is_closed for client in clients)
        assert not app.state.ready
        assert not hasattr(app.state, "search")

    asyncio.run(run())


@pytest.mark.parametrize("status", [200, 500])
def test_benchmark_rejects_http_errors_with_success_body(
    monkeypatch: pytest.MonkeyPatch, status: int, capsys: pytest.CaptureFixture[str]
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health/ready":
            return httpx.Response(200)
        if "/invalid/" in request.url.path:
            return httpx.Response(422)
        if "004353" in request.url.path:
            return httpx.Response(200, json={"total": 0})
        return httpx.Response(
            status,
            json={
                "status": "COMPLETE",
                "total": 4,
                "providers": [{"source": "SALES"}, {"source": "SERVICE"}],
                "documents": [{"source": "SALES"}, {"source": "SERVICE"}] * 2,
            },
        )

    original = httpx.AsyncClient

    def client(**kwargs: object) -> httpx.AsyncClient:
        return original(
            transport=httpx.MockTransport(handler),
            **kwargs,  # type: ignore[arg-type]
        )

    monkeypatch.setattr("scripts.benchmark.httpx.AsyncClient", client)
    assert asyncio.run(measure("http://local", 4, 2, "COMPLETE")) == (status == 200)
    report = json.loads(capsys.readouterr().out)
    assert report["requests"] == 4
    assert report["unexpected_error_ratio"] == (0 if status == 200 else 1)
