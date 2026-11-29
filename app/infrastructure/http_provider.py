from datetime import UTC, datetime
from typing import Annotated

import httpx
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from pydantic import BaseModel, StringConstraints, ValidationError

from app.application.search import ErrorCode, ProviderError
from app.domain.documents import Document, DocumentType, Source
from observability.telemetry import request_id

Text = Annotated[str, StringConstraints(strict=True, min_length=1)]
MAX_BYTES = 1024 * 1024
MAX_DOCUMENTS = 1000


class SalesRow(BaseModel):
    documentId: Text
    documentType: Text
    documentName: Text
    createdAt: Text


class ServiceRow(BaseModel):
    id: Text
    category: Text
    title: Text
    created_date: Text


class SalesPayload(BaseModel):
    vehicleVin: Text
    salesDocuments: list[SalesRow]


class ServicePayload(BaseModel):
    vin: Text
    records: list[ServiceRow]


class HttpProvider:
    def __init__(self, source: Source, client: httpx.AsyncClient) -> None:
        self.source = source
        self.client = client

    async def fetch_documents(self, vin: str) -> list[Document]:
        headers = {"Accept-Encoding": "identity", "X-Request-ID": request_id.get()}
        TraceContextTextMapPropagator().inject(headers)
        try:
            async with self.client.stream(
                "GET",
                f"/{self.source.lower()}/v1/vehicles/{vin}/documents",
                follow_redirects=False,
                headers=headers,
            ) as response:
                if response.status_code != 200:
                    raise ProviderError(
                        ErrorCode.HTTP,
                        http_status=response.status_code,
                        transient=response.status_code in {502, 503, 504},
                    )
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ProviderError(ErrorCode.CONTRACT)
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(body) + len(chunk) > MAX_BYTES:
                        raise ProviderError(ErrorCode.CONTRACT)
                    body.extend(chunk)
        except httpx.PoolTimeout as exc:
            raise ProviderError(ErrorCode.OVERLOAD) from exc
        except httpx.TimeoutException as exc:
            raise ProviderError(
                ErrorCode.TIMEOUT,
                transient=isinstance(exc, (httpx.ConnectTimeout, httpx.ReadTimeout)),
            ) from exc
        except (httpx.NetworkError, httpx.RemoteProtocolError) as exc:
            raise ProviderError(
                ErrorCode.TRANSPORT,
                transient=isinstance(exc, (httpx.ConnectError, httpx.ReadError)),
            ) from exc
        return self._parse(body, vin)

    def _parse(self, body: bytearray, vin: str) -> list[Document]:
        try:
            if self.source == Source.SALES:
                sales = SalesPayload.model_validate_json(body, strict=True)
                provider_vin = sales.vehicleVin
                rows = [
                    (r.documentId, r.documentType, r.documentName, r.createdAt)
                    for r in sales.salesDocuments
                ]
            else:
                service = ServicePayload.model_validate_json(body, strict=True)
                provider_vin = service.vin
                rows = [
                    (r.id, r.category, r.title, r.created_date) for r in service.records
                ]
            if provider_vin != vin or len(rows) > MAX_DOCUMENTS:
                raise ProviderError(ErrorCode.CONTRACT)
            documents: dict[str, Document] = {}
            for external_id, kind, title, timestamp in rows:
                try:
                    created_at = datetime.fromisoformat(timestamp)
                except ValueError as exc:
                    raise ProviderError(ErrorCode.CONTRACT) from exc
                if created_at.tzinfo is None:
                    raise ProviderError(ErrorCode.CONTRACT)
                try:
                    utc = created_at.astimezone(UTC)
                except OverflowError as exc:
                    raise ProviderError(ErrorCode.CONTRACT) from exc
                document = Document(
                    id=f"{self.source.lower()}:{external_id}",
                    external_id=external_id,
                    vin=vin,
                    title=title,
                    source=self.source,
                    created_at=utc,
                    document_type=DocumentType(kind)
                    if kind in DocumentType
                    else DocumentType.OTHER,
                )
                if documents.get(external_id, document) != document:
                    raise ProviderError(ErrorCode.CONTRACT)
                documents[external_id] = document
        except ValidationError as exc:
            raise ProviderError(ErrorCode.CONTRACT) from exc
        return list(documents.values())
