import asyncio
from collections.abc import Sequence
from enum import StrEnum
from time import monotonic
from typing import Literal, Protocol

from pydantic import BaseModel

from app.domain.documents import Document


class ErrorCode(StrEnum):
    CIRCUIT_OPEN = "PROVIDER_CIRCUIT_OPEN"
    TIMEOUT = "PROVIDER_TIMEOUT"
    OVERLOAD = "PROVIDER_OVERLOADED"
    TRANSPORT = "PROVIDER_TRANSPORT_ERROR"
    HTTP = "PROVIDER_HTTP_ERROR"
    CONTRACT = "PROVIDER_INVALID_PAYLOAD"


class ProviderError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        *,
        transient: bool = False,
        http_status: int | None = None,
    ) -> None:
        self.transient = transient
        self.http_status = http_status
        super().__init__(code)
        self.code = code


class Provider(Protocol):
    """Fetch documents from one source for SearchDocuments.

    See app/bootstrap.py for the providers passed to SearchDocuments.
    """

    @property
    def source(self) -> str: ...

    async def fetch_documents(self, vin: str) -> list[Document]: ...


class Outcome(BaseModel):
    source: str
    status: Literal[
        "SUCCESS", "EMPTY", "TIMEOUT", "FAILED", "OVERLOADED", "CIRCUIT_OPEN"
    ]
    document_count: int | None
    latency_ms: int
    error_code: ErrorCode | None = None


class SearchResult(BaseModel):
    vin: str
    status: Literal["COMPLETE", "PARTIAL", "UNAVAILABLE"]
    total: int
    documents: list[Document]
    providers: list[Outcome]
    request_id: str


async def query(
    provider: Provider, vin: str, deadline: float
) -> tuple[list[Document], Outcome]:
    start = monotonic()
    try:
        budget = asyncio.timeout_at(deadline)
        try:
            async with budget:
                documents = await provider.fetch_documents(vin)
        except TimeoutError as exc:
            if not budget.expired():
                raise
            raise ProviderError(ErrorCode.TIMEOUT) from exc
    except ProviderError as exc:
        status: Literal["TIMEOUT", "FAILED", "OVERLOADED", "CIRCUIT_OPEN"] = "FAILED"
        if exc.code == ErrorCode.TIMEOUT:
            status = "TIMEOUT"
        elif exc.code == ErrorCode.CIRCUIT_OPEN:
            status = "CIRCUIT_OPEN"
        elif exc.code == ErrorCode.OVERLOAD:
            status = "OVERLOADED"
        return [], Outcome(
            source=provider.source,
            status=status,
            document_count=None,
            latency_ms=int((monotonic() - start) * 1000),
            error_code=exc.code,
        )
    return documents, Outcome(
        source=provider.source,
        status="SUCCESS" if documents else "EMPTY",
        document_count=len(documents),
        latency_ms=int((monotonic() - start) * 1000),
    )


class DocumentSearch(Protocol):
    """Search across providers on behalf of the documents API route.

    See app/bootstrap.py for the implementation assigned to app.state.search.
    """

    async def search(self, vin: str, request_id: str) -> SearchResult: ...


class SearchDocuments:
    def __init__(self, providers: Sequence[Provider], timeout: float = 3.0) -> None:
        self.providers = tuple(providers)
        sources = [provider.source for provider in self.providers]
        if not sources or len({source.casefold() for source in sources}) != len(
            sources
        ):
            raise ValueError("Register at least one provider with a unique source")
        self.timeout = timeout

    async def search(self, vin: str, request_id: str) -> SearchResult:
        deadline = asyncio.get_running_loop().time() + self.timeout
        tasks = [
            asyncio.create_task(query(provider, vin, deadline))
            for provider in self.providers
        ]
        try:
            results = await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

        documents = [document for batch, _ in results for document in batch]
        documents.sort(key=lambda document: document.id)
        documents.sort(key=lambda document: document.created_at, reverse=True)
        outcomes = [outcome for _, outcome in results]
        successes = sum(outcome.error_code is None for outcome in outcomes)
        return SearchResult(
            vin=vin,
            status=(
                "COMPLETE"
                if successes == len(outcomes)
                else "PARTIAL"
                if successes
                else "UNAVAILABLE"
            ),
            total=len(documents),
            documents=documents,
            providers=outcomes,
            request_id=request_id,
        )
