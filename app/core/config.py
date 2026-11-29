from dataclasses import dataclass
from os import getenv

from app.core.resilience_config import ResilienceSettings


@dataclass(frozen=True)
class Settings:
    name: str = "Unified Document Viewer"
    sales_url: str = "http://127.0.0.1:8001"
    service_url: str = "http://127.0.0.1:8002"
    resilience: ResilienceSettings = ResilienceSettings()

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            name=getenv("APP_NAME", cls.name),
            sales_url=getenv("SALES_URL", cls.sales_url),
            service_url=getenv("SERVICE_URL", cls.service_url),
        )
