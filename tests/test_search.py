import asyncio
import json
from collections.abc import Callable, Coroutine

import httpx
import pytest

from app.application.search import SearchDocuments
from app.domain.documents import Source
from app.infrastructure import http_provider
from app.infrastructure.http_provider import HttpProvider
from app.main import create_app

VIN = "1HGCM82633A004352"
PATH = f"/api/v1/vehicles/{VIN}/documents"


def sales_row(id: str = "001", title: str = "Invoice") -> dict[str, str]:
    return {
        "documentId": id,
        "documentName": title,
        "documentType": "NEW_TYPE",
        "createdAt": "2026-11-20T10:00:00+01:00",
    }


async def run_request(
    handler: Callable[[httpx.Request], Coroutine[None, None, httpx.Response]],
    path: str = PATH,
) -> httpx.Response:
    app = create_app()
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://sales"
        ) as sales,
        httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://service"
        ) as service,
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://backend"
        ) as backend,
    ):
        app.state.search = SearchDocuments(
            [HttpProvider(Source.SALES, sales), HttpProvider(Source.SERVICE, service)]
        )
        return await backend.get(path)


def test_providers_overlap_and_results_are_normalized() -> None:
    async def run() -> None:
        arrived: set[str] = set()
        barrier = asyncio.Event()

        async def handler(request: httpx.Request) -> httpx.Response:
            host = request.url.host
            assert request.url.path == f"/{host}/v1/vehicles/{VIN}/documents"
            arrived.add(host)
            if arrived == {"sales", "service"}:
                barrier.set()
            await barrier.wait()
            if host == "sales":
                return httpx.Response(
                    200,
                    json={
                        "vehicleVin": VIN,
                        "salesDocuments": [sales_row("002"), sales_row(), sales_row()],
                    },
                )
            return httpx.Response(
                200,
                json={
                    "vin": VIN,
                    "records": [
                        {
                            "id": "001",
                            "category": "MAINTENANCE",
                            "title": "Service",
                            "created_date": "2026-11-20T09:00:00Z",
                        }
                    ],
                },
            )

        async with asyncio.timeout(3):
            response = await run_request(
                handler, PATH.replace(VIN, f"%20{VIN.lower()}%20")
            )
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        data = response.json()
        assert data["request_id"] == response.headers["X-Request-ID"]
        assert data["status"] == "COMPLETE"
        assert data["total"] == 3
        assert [d["id"] for d in data["documents"]] == [
            "sales:001",
            "sales:002",
            "service:001",
        ]
        assert [d["source"] for d in data["documents"]] == ["SALES", "SALES", "SERVICE"]
        assert data["documents"][0]["created_at"] == "2026-11-20T09:00:00Z"
        assert data["documents"][0]["document_type"] == "OTHER"

    asyncio.run(run())


@pytest.mark.parametrize(
    ("sales", "service", "status", "code"),
    [
        (200, 200, "COMPLETE", 200),
        (200, 503, "PARTIAL", 200),
        (503, 200, "PARTIAL", 200),
        (404, 503, "UNAVAILABLE", 503),
    ],
)
def test_empty_and_failed_outcomes(
    sales: int, service: int, status: str, code: int
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "sales":
            return httpx.Response(sales, json={"vehicleVin": VIN, "salesDocuments": []})
        return httpx.Response(service, json={"vin": VIN, "records": []})

    response = asyncio.run(run_request(handler))
    assert response.status_code == code
    data = response.json()
    assert data["status"] == status
    assert data["documents"] == []
    assert [p["source"] for p in data["providers"]] == ["SALES", "SERVICE"]
    assert [p["status"] for p in data["providers"]] == [
        "EMPTY" if value == 200 else "FAILED" for value in (sales, service)
    ]
    assert [p["document_count"] for p in data["providers"]] == [
        0 if value == 200 else None for value in (sales, service)
    ]


@pytest.mark.parametrize(
    "bad_vin", ["invalid", "1HGCM82633A00435I", "ſHGCM82633A004352"]
)
def test_invalid_vin_never_calls_providers(bad_vin: str) -> None:
    async def handler(_request: httpx.Request) -> httpx.Response:
        pytest.fail("Invalid VIN reached a provider")

    assert (
        asyncio.run(run_request(handler, PATH.replace(VIN, bad_vin))).status_code == 422
    )


@pytest.mark.parametrize(
    "scenario",
    [
        "mismatched_vin",
        "conflict",
        "invalid_schema",
        "too_many",
        "too_large",
        "redirect",
        "timeout",
    ],
)
def test_bad_upstream_is_a_typed_failure(
    scenario: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "service":
            return httpx.Response(200, json={"vin": VIN, "records": []})
        if scenario == "redirect":
            return httpx.Response(302, headers={"Location": "http://other/redirect"})
        if scenario == "timeout":
            raise httpx.ReadTimeout("upstream details")
        body: dict[str, object] = {"vehicleVin": VIN, "salesDocuments": [sales_row()]}
        if scenario == "mismatched_vin":
            body["vehicleVin"] = "1HGCM82633A004353"
        elif scenario == "conflict":
            body["salesDocuments"] = [sales_row(), sales_row(title="Conflicting")]
        elif scenario == "invalid_schema":
            body["salesDocuments"] = [{"documentId": 1}]
        elif scenario == "too_many":
            monkeypatch.setattr(http_provider, "MAX_DOCUMENTS", 1)
            body["salesDocuments"] = [sales_row(), sales_row("002")]
        elif scenario == "too_large":
            monkeypatch.setattr(http_provider, "MAX_BYTES", 64)
        return httpx.Response(200, content=json.dumps(body))

    response = asyncio.run(run_request(handler))
    assert response.status_code == 200
    assert response.json()["status"] == "PARTIAL"
    outcome = response.json()["providers"][0]
    assert outcome["document_count"] is None
    assert outcome["error_code"] == {
        "redirect": "PROVIDER_HTTP_ERROR",
        "timeout": "PROVIDER_TIMEOUT",
    }.get(scenario, "PROVIDER_INVALID_PAYLOAD")
