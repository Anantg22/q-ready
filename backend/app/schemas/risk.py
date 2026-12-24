from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class CryptoClassificationRead(BaseModel):
    modern_classical: list[str]
    legacy_deprecated: list[str]
    quantum_sensitive_public_key: list[str]
    evidence: list[str]
    summary: str
    post_quantum_key_exchange: list[str] = []
    pq_key_exchange_status: str = "unknown"


class HndlAssessmentRead(BaseModel):
    level: str
    score: float
    rationale: str
    contributing_evidence: list[str]
    recommended_action: str


class MoscaAssessmentRead(BaseModel):
    shelf_life_years: int
    migration_years: int
    threat_year: int
    regulatory_target_year: int
    start_by_year: int
    complete_by_year: int
    years_remaining: int
    status: str
    applies_to: str
    rationale: str


class RiskScoreRead(BaseModel):
    id: int
    asset_id: int
    internet_exposure_score: float
    crypto_weakness_score: float
    confidentiality_horizon_score: float
    business_criticality_score: float
    crypto_agility_score: float
    total_score: float
    risk_label: str
    rationale: str
    created_at: datetime
    crypto_classification: CryptoClassificationRead
    hndl: HndlAssessmentRead
    mosca: MoscaAssessmentRead | None = None
    scan_evidence: Literal["current", "failed", "not_scanned"]

    model_config = ConfigDict(from_attributes=True)


class OrganizationRiskRead(BaseModel):
    organization_id: int
    total_score: float
    risk_label: str
    rationale: str
    asset_count: int
    asset_scores: list[RiskScoreRead]