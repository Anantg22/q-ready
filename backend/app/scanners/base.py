from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any


@dataclass
class ScanResult:
    scanner: str
    target: str
    scan_status: str
    started_at: datetime
    completed_at: datetime | None = None
    raw_output: dict[str, Any] = field(default_factory=dict)
    normalized_output: dict[str, Any] = field(default_factory=dict)
    error_message: str | None = None

    def raw_for_storage(self) -> dict[str, Any]:
        return self.raw_output

    def normalized_for_storage(self) -> dict[str, Any]:
        return self.normalized_output


class BaseScanner(ABC):
    name: str

    @abstractmethod
    async def scan(self, target: str) -> ScanResult:
        """Run a passive TLS/certificate assessment for an explicitly submitted target."""


def now_utc() -> datetime:
    return datetime.now(UTC)