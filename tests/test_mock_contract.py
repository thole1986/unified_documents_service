from importlib import import_module

import pytest
from fastapi.testclient import TestClient

VIN = "1HGCM82633A004352"
EMPTY_VIN = "1HGCM82633A004353"


@pytest.mark.parametrize(
    ("provider", "vin_key", "list_key", "first"),
    [
        (
            "sales",
            "vehicleVin",
            "salesDocuments",
            {
                "documentId": "001",
                "documentType": "INVOICE",
                "documentName": "Sales Invoice",
                "createdAt": "2026-09-15T08:00:00Z",
            },
        ),
        (
            "service",
            "vin",
            "records",
            {
                "id": "001",
                "category": "MAINTENANCE",
                "title": "Maintenance Report",
                "created_date": "2026-11-20T09:00:00Z",
            },
        ),
    ],
)
def test_contract(
    provider: str, vin_key: str, list_key: str, first: dict[str, str]
) -> None:
    prefix = f"/{provider}/v1/vehicles"
    with TestClient(import_module(provider).create_app()) as client:
        response = client.get(f"{prefix}/{VIN}/documents")
        assert response.status_code == 200
        data = response.json()
        assert set(data) == {vin_key, list_key}
        assert data[vin_key] == VIN
        assert len(data[list_key]) == 2
        assert data[list_key][0] == first
        empty = client.get(f"{prefix}/{EMPTY_VIN}/documents")
        assert empty.status_code == 200
        assert empty.json() == {vin_key: EMPTY_VIN, list_key: []}
        other = "service" if provider == "sales" else "sales"
        assert client.get(f"/{other}/v1/vehicles/{VIN}/documents").status_code == 404


@pytest.mark.parametrize("provider", ["sales", "service"])
@pytest.mark.parametrize(
    "mode",
    [
        "normal",
        "empty",
        "slow",
        "unavailable",
        "flaky",
        "rate_limited",
        "invalid_schema",
    ],
)
def test_fault_modes(provider: str, mode: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MOCK_ENV", "test")
    monkeypatch.setenv("MOCK_MODE", mode)
    waits: list[float] = []

    async def fake_sleep(delay: float) -> None:
        waits.append(delay)

    monkeypatch.setattr(import_module("mock_api"), "sleep", fake_sleep)
    app = import_module(provider).create_app()
    path = f"/{provider}/v1/vehicles/{VIN}/documents"
    expected = {"unavailable": 503, "flaky": 503, "rate_limited": 429}.get(mode, 200)
    for _ in range(2):
        with TestClient(app) as client:
            response = client.get(path)
            assert response.status_code == expected
            if mode == "flaky":
                assert client.get(path).status_code == 200
            elif mode == "rate_limited":
                assert response.headers["Retry-After"] == "1"
            elif mode == "invalid_schema":
                assert response.json() == {"unexpected": True}
            elif expected == 200:
                key = "salesDocuments" if provider == "sales" else "records"
                assert len(response.json()[key]) == (0 if mode == "empty" else 2)
    assert waits == ([1.5, 1.5] if mode == "slow" else [])


def test_faults_require_dev_or_test(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MOCK_ENV", raising=False)
    monkeypatch.setenv("MOCK_MODE", "flaky")
    with pytest.raises(ValueError, match="outside dev/test"):
        import_module("sales").create_app()
