from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


class Source(StrEnum):
    SALES = "SALES"
    SERVICE = "SERVICE"


class DocumentType(StrEnum):
    INVOICE = "INVOICE"
    CONTRACT = "CONTRACT"
    MAINTENANCE = "MAINTENANCE"
    OTHER = "OTHER"


class Document(BaseModel):
    id: str
    external_id: str
    vin: str
    title: str
    document_type: DocumentType
    source: Source
    created_at: datetime
