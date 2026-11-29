import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, replace

import pytest

from app.application.search import ErrorCode, ProviderError, SearchDocuments
from app.domain.documents import Document, Source
from app.infrastructure import resilience
from app.infrastructure.resilience import ResilienceSettings, ResilientProvider

FAST = ResilienceSettings(backoff_multiplier=0, backoff_cap=0)


@dataclass
class Stub:
    action: Callable[[], Coroutine[None, None, list[Document]]]
    source: str = Source.SALES
    calls: int = 0

    async def fetch_documents(self, _vin: str) -> list[Document]:
        self.calls += 1
        return await self.action()


async def success() -> list[Document]:
    return []


@pytest.mark.parametrize(
    ("code", "transient", "count"),
    [
        (ErrorCode.HTTP, True, 3),
        (ErrorCode.HTTP, False, 1),
        (ErrorCode.CONTRACT, False, 1),
        (ErrorCode.OVERLOAD, False, 1),
    ],
)
def test_retry_ceiling(code: ErrorCode, transient: bool, count: int) -> None:
    async def fail() -> list[Document]:
        raise ProviderError(code, transient=transient)

    stub = Stub(fail)
    provider = ResilientProvider(stub, FAST)
    with pytest.raises(ProviderError) as error:
        asyncio.run(provider.fetch_documents("vin"))
    assert error.value.code == code
    assert stub.calls == count


def test_deadlines_preserve_completed_branch_and_clean_up() -> None:
    async def run() -> None:
        stopped = asyncio.Event()

        async def hang() -> list[Document]:
            try:
                await asyncio.Future()
            finally:
                stopped.set()
            raise AssertionError("unreachable")

        stub = Stub(hang)
        sales = ResilientProvider(stub, replace(FAST, attempt_timeout=0.01))
        with pytest.raises(ProviderError) as error:
            await sales.fetch_documents("vin")
        assert error.value.code == ErrorCode.TIMEOUT
        assert stub.calls == 3
        assert stopped.is_set()

        stopped.clear()
        sales = ResilientProvider(
            stub, replace(FAST, provider_timeout=0.01, failure_threshold=1)
        )
        with pytest.raises(ProviderError) as error:
            await sales.fetch_documents("vin")
        assert error.value.code == ErrorCode.TIMEOUT
        with pytest.raises(ProviderError) as error:
            await sales.fetch_documents("vin")
        assert error.value.code == ErrorCode.CIRCUIT_OPEN
        assert stub.calls == 4

        stopped.clear()
        healthy = Stub(success, Source.SERVICE)
        result = await SearchDocuments([stub, healthy], timeout=0.02).search(
            "vin", "id"
        )
        assert result.status == "PARTIAL"
        assert [p.status for p in result.providers] == ["TIMEOUT", "EMPTY"]
        assert stopped.is_set()

    asyncio.run(run())


def test_open_single_probe_and_stale_success(monkeypatch: pytest.MonkeyPatch) -> None:
    async def run() -> None:
        now = 0.0
        monkeypatch.setattr(resilience, "monotonic", lambda: now)
        entered, release = asyncio.Event(), asyncio.Event()
        probe_entered, probe_release = asyncio.Event(), asyncio.Event()
        sequence = 0

        async def upstream() -> list[Document]:
            nonlocal sequence
            sequence += 1
            if sequence == 1:
                entered.set()
                await release.wait()
            elif sequence <= 4:
                raise ProviderError(ErrorCode.HTTP, transient=True, http_status=503)
            elif sequence == 5:
                probe_entered.set()
                await probe_release.wait()
                raise ProviderError(ErrorCode.HTTP, transient=True, http_status=503)
            return []

        stub = Stub(upstream)
        provider = ResilientProvider(stub, replace(FAST, failure_threshold=1))
        stale = asyncio.create_task(provider.fetch_documents("vin"))
        await entered.wait()
        with pytest.raises(ProviderError, match="PROVIDER_HTTP_ERROR"):
            await provider.fetch_documents("vin")
        assert stub.calls == 4
        release.set()
        assert await stale == []
        with pytest.raises(ProviderError, match="PROVIDER_CIRCUIT_OPEN"):
            await provider.fetch_documents("vin")
        assert stub.calls == 4

        now = 30.0
        probe = asyncio.create_task(provider.fetch_documents("vin"))
        await probe_entered.wait()
        with pytest.raises(ProviderError, match="PROVIDER_CIRCUIT_OPEN"):
            await provider.fetch_documents("vin")
        probe_release.set()
        with pytest.raises(ProviderError, match="PROVIDER_HTTP_ERROR"):
            await probe
        assert stub.calls == 5

        now = 60.0
        assert await provider.fetch_documents("vin") == []
        assert await provider.fetch_documents("vin") == []

    asyncio.run(run())


def test_bulkhead_isolation_and_no_permit_leak() -> None:
    async def run() -> None:
        entered = asyncio.Event()

        async def hang() -> list[Document]:
            entered.set()
            await asyncio.Future()
            raise AssertionError("unreachable")

        settings = replace(FAST, concurrency=1, max_waiters=1, queue_timeout=0.01)
        stub = Stub(hang)
        sales = ResilientProvider(stub, settings)
        service = ResilientProvider(Stub(success, Source.SERVICE), settings)
        active = asyncio.create_task(sales.fetch_documents("vin"))
        await entered.wait()
        queued = asyncio.create_task(sales.fetch_documents("vin"))
        await asyncio.sleep(0)
        with pytest.raises(ProviderError, match="PROVIDER_OVERLOADED"):
            await sales.fetch_documents("vin")
        assert await service.fetch_documents("vin") == []
        with pytest.raises(ProviderError, match="PROVIDER_OVERLOADED"):
            await queued
        active.cancel()
        with pytest.raises(asyncio.CancelledError):
            await active
        assert stub.calls == 1
        stub.action = success
        assert await sales.fetch_documents("vin") == []

    asyncio.run(run())


def test_cancelled_probe_releases_reservation(monkeypatch: pytest.MonkeyPatch) -> None:
    async def run() -> None:
        now = 0.0
        monkeypatch.setattr(resilience, "monotonic", lambda: now)

        async def fail() -> list[Document]:
            raise ProviderError(ErrorCode.CONTRACT)

        stub = Stub(fail)
        provider = ResilientProvider(stub, replace(FAST, failure_threshold=1))
        with pytest.raises(ProviderError, match="PROVIDER_INVALID_PAYLOAD"):
            await provider.fetch_documents("vin")

        entered = asyncio.Event()

        async def hang() -> list[Document]:
            entered.set()
            await asyncio.Future()
            raise AssertionError("unreachable")

        now = 30.0
        stub.action = hang
        probe = asyncio.create_task(provider.fetch_documents("vin"))
        await entered.wait()
        probe.cancel()
        with pytest.raises(asyncio.CancelledError):
            await probe
        stub.action = success
        assert await provider.fetch_documents("vin") == []
        assert stub.calls == 3

    asyncio.run(run())


def test_retry_skips_backoff_that_cannot_fit(monkeypatch: pytest.MonkeyPatch) -> None:
    from tenacity import wait_fixed

    monkeypatch.setattr(
        resilience, "wait_random_exponential", lambda **_: wait_fixed(1)
    )

    async def fail() -> list[Document]:
        raise ProviderError(ErrorCode.HTTP, transient=True, http_status=503)

    stub = Stub(fail)
    provider = ResilientProvider(stub, replace(FAST, provider_timeout=0.1))
    with pytest.raises(ProviderError, match="PROVIDER_HTTP_ERROR"):
        asyncio.run(provider.fetch_documents("vin"))
    assert stub.calls == 1


def test_excluded_failure_does_not_reset_breaker() -> None:
    async def run() -> None:
        statuses = iter([500, 429, 500])

        async def fail() -> list[Document]:
            raise ProviderError(ErrorCode.HTTP, http_status=next(statuses))

        stub = Stub(fail)
        provider = ResilientProvider(stub, replace(FAST, failure_threshold=2))
        for _ in range(3):
            with pytest.raises(ProviderError, match="PROVIDER_HTTP_ERROR"):
                await provider.fetch_documents("vin")
        with pytest.raises(ProviderError, match="PROVIDER_CIRCUIT_OPEN"):
            await provider.fetch_documents("vin")
        assert stub.calls == 3

    asyncio.run(run())


@pytest.mark.parametrize(
    ("successful", "status"),
    [
        (3, "COMPLETE"),
        (2, "PARTIAL"),
        (1, "PARTIAL"),
        (0, "UNAVAILABLE"),
    ],
)
def test_search_supports_a_third_provider(successful: int, status: str) -> None:
    async def fail() -> list[Document]:
        raise ProviderError(ErrorCode.HTTP)

    providers = [
        Stub(success if index < successful else fail, source)
        for index, source in enumerate(["SALES", "SERVICE", "WARRANTY"])
    ]
    result = asyncio.run(SearchDocuments(providers).search("vin", "id"))
    assert result.status == status
    assert [outcome.source for outcome in result.providers] == [
        "SALES",
        "SERVICE",
        "WARRANTY",
    ]
    assert [outcome.status for outcome in result.providers] == [
        "EMPTY" if index < successful else "FAILED" for index in range(3)
    ]
    assert [provider.calls for provider in providers] == [1, 1, 1]


def test_search_rejects_empty_or_duplicate_provider_registrations() -> None:
    with pytest.raises(ValueError, match="unique source"):
        SearchDocuments([])
    with pytest.raises(ValueError, match="unique source"):
        SearchDocuments([Stub(success, "SALES"), Stub(success, "sales")])
