"""Assert synthetic backend demo outcomes against a running local stack."""

import argparse
import asyncio

import httpx

from app.application.search import SearchResult

DEMO_VIN = "1HGCM82633A004352"
EMPTY_VIN = "1HGCM82633A004353"


def verify(response: httpx.Response, expected: str, empty: bool) -> SearchResult:
    if response.status_code != (503 if expected == "UNAVAILABLE" else 200):
        raise ValueError("Unexpected HTTP status")
    result = SearchResult.model_validate(response.json())
    if result.status != expected:
        raise ValueError("Unexpected search outcome")
    if [provider.source for provider in result.providers] != ["SALES", "SERVICE"]:
        raise ValueError("Unexpected provider identity/order")
    successful = {
        provider.source
        for provider in result.providers
        if provider.status in {"SUCCESS", "EMPTY"}
    }
    required = {"COMPLETE": 2, "PARTIAL": 1, "UNAVAILABLE": 0}[expected]
    if len(successful) != required:
        raise ValueError("Incorrect successful provider count")
    expected_count = 0 if empty else required * 2
    if result.total != expected_count or len(result.documents) != expected_count:
        raise ValueError("Unexpected synthetic document count")
    if not empty and {doc.source for doc in result.documents} != successful:
        raise ValueError("Document sources do not match successful providers")
    return result


async def demo(base_url: str, expected: str, sales_open: bool) -> None:
    async with httpx.AsyncClient(base_url=base_url, timeout=5) as client:
        (await client.get("/health/ready")).raise_for_status()
        invalid = await client.get("/api/v1/vehicles/invalid/documents")
        if invalid.status_code != 422:
            raise ValueError("Invalid VIN was not rejected")
        # Six logical calls exceed the default five-failure breaker threshold.
        for _ in range(6 if sales_open else 1):
            result = verify(
                await client.get(f"/api/v1/vehicles/{DEMO_VIN}/documents"),
                expected,
                False,
            )
        if sales_open and result.providers[0].status != "CIRCUIT_OPEN":
            raise ValueError("Sales breaker did not open")
        verify(
            await client.get(f"/api/v1/vehicles/{EMPTY_VIN}/documents"),
            expected,
            True,
        )
        print(f"PASS: {expected}, invalid VIN, empty result, source identity")
        if sales_open:
            print("PASS: Sales CIRCUIT_OPEN")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--expected", choices=["COMPLETE", "PARTIAL", "UNAVAILABLE"], default="COMPLETE"
    )
    parser.add_argument("--sales-open", action="store_true")
    args = parser.parse_args()
    asyncio.run(demo(args.url, args.expected, args.sales_open))


if __name__ == "__main__":
    main()
