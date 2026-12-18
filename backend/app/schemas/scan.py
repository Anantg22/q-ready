from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict


class ScannerName(str, Enum):
    demo = "demo"
    openssl = "openssl"


class ScanStatus(str, Enum):
    completed = "completed"
    failed = "failed"


class ScanRequest(BaseModel):
    scanner: ScannerName = ScannerName.demo


class ScanResultRead(BaseModel):
    id: int
    asset_id: int
    scanner: str
    scan_status: str
    started_at: datetime
    completed_at: datetime | None
    raw_output: dict[str, Any] | None
    normalized_output: dict[str, Any] | None
    error_message: str | None

    model_config = ConfigDict(from_attributes=True)


class FindingRead(BaseModel):
    id: int
    asset_id: int
    scan_result_id: int
    category: str
    title: str
    description: str
    severity: str
    evidence: str
    recommendation: str
    quantum_relevance: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)