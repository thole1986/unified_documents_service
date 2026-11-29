"""Bounded local synthetic-data benchmark; prints aggregates, never documents."""

import argparse
import asyncio
import json
from collections import Counter
from math import ceil
from time import perf_counter

import httpx

PATH = "/api/v1/vehicles/1HGCM82633A004352/documents"


async def measure(url: str, requests: int, concurrency: int, expected: str) -> bool:
    latencies: list[float] = []
    outcomes: Counter[str] = Counter()
    errors = 0
    next_request = iter(range(requests))
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=5) as client:
        # Startup/readiness and warmup are excluded from the measured sample.
        for _ in range(100):
            try:
                response = await client.get("/health/ready")
                if response.status_code == 200:
                    break
            except httpx.TransportError:
                pass
            await asyncio.sleep(0.1)
        else:
            raise RuntimeError("Backend did not become ready")
        for vin, total in [("invalid", None), ("1HGCM82633A004353", 0)]:
            response = await client.get(f"/api/v1/vehicles/{vin}/documents")
            if total is None:
                assert response.status_code == 422
            else:
                assert response.status_code == 200
                assert response.json()["total"] == total

        async def worker() -> None:
            nonlocal errors
            for _ in next_request:
                start = perf_counter()
                try:
                    response = await client.get(PATH)
                    data = response.json()
                    outcome = str(data.get("status", "INVALID"))
                    outcomes[outcome] += 1
                    valid = (
                        response.status_code == 200
                        and outcome == expected
                        and data["total"] == (4 if expected == "COMPLETE" else 2)
                        and len(data["documents"]) == data["total"]
                        and len(data["documents"]) == data["total"]
                        and [p["source"] for p in data["providers"]]
                        == ["SALES", "SERVICE"]
                        and {d["source"] for d in data["documents"]}
                        == (
                            {"SALES", "SERVICE"}
                            if expected == "COMPLETE"
                            else {"SERVICE"}
                        )
                    )
                    errors += int(not valid)
                except (httpx.HTTPError, ValueError, KeyError, TypeError):
                    errors += 1
                    outcomes["CLIENT_ERROR"] += 1
                finally:
                    latencies.append((perf_counter() - start) * 1000)

        started = perf_counter()
        await asyncio.gather(*(worker() for _ in range(concurrency)))
        elapsed = perf_counter() - started
    ordered = sorted(latencies)
    print(
        json.dumps(
            {
                "requests": requests,
                "concurrency": concurrency,
                "elapsed_seconds": round(elapsed, 3),
                "requests_per_second": round(requests / elapsed, 2),
                "p50_ms": round(ordered[ceil(requests * 0.5) - 1], 2),
                "p95_ms": round(ordered[ceil(requests * 0.95) - 1], 2),
                "max_ms": round(ordered[-1], 2),
                "unexpected_error_ratio": errors / requests,
                "outcomes": dict(outcomes),
            },
            sort_keys=True,
        )
    )
    return errors == 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--concurrency", type=int, default=5)
    parser.add_argument(
        "--expected", choices=["COMPLETE", "PARTIAL"], default="COMPLETE"
    )
    args = parser.parse_args()
    if not 1 <= args.concurrency <= 10 or not 1 <= args.requests <= 10000:
        parser.error("Use 1..10 workers and 1..10000 requests")
    raise SystemExit(
        0
        if asyncio.run(
            measure(
                "http://127.0.0.1:18080",
                args.requests,
                args.concurrency,
                args.expected,
            )
        )
        else 1
    )


if __name__ == "__main__":
    main()
