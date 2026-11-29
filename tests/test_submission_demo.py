import httpx
import pytest

from scripts.submission_demo import EMPTY_VIN, verify


def response(status: str, http_status: int = 200) -> httpx.Response:
    return httpx.Response(
        http_status,
        json={
            "vin": EMPTY_VIN,
            "status": status,
            "total": 0,
            "documents": [],
            "providers": [
                {
                    "source": source,
                    "status": "EMPTY" if success else "FAILED",
                    "document_count": 0 if success else None,
                    "latency_ms": 0,
                    "error_code": None if success else "PROVIDER_HTTP_ERROR",
                }
                for source, success in [
                    ("SALES", status == "COMPLETE"),
                    ("SERVICE", status != "UNAVAILABLE"),
                ]
            ],
            "request_id": "synthetic",
        },
    )


@pytest.mark.parametrize(
    ("status", "code"), [("COMPLETE", 200), ("PARTIAL", 200), ("UNAVAILABLE", 503)]
)
def test_demo_accepts_explicit_empty_outcomes(status: str, code: int) -> None:
    assert verify(response(status, code), status, True).total == 0


def test_demo_rejects_fake_success_and_missing_provider() -> None:
    with pytest.raises(ValueError, match="HTTP status"):
        verify(response("COMPLETE", 500), "COMPLETE", True)
    body = response("COMPLETE").json()
    body["providers"].pop()
    with pytest.raises(ValueError, match="identity/order"):
        verify(httpx.Response(200, json=body), "COMPLETE", True)
    with pytest.raises(ValueError, match="document count"):
        verify(response("COMPLETE"), "COMPLETE", False)
