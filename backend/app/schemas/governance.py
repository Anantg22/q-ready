from datetime import datetime

from pydantic import BaseModel, ConfigDict


class GovernanceMappingRead(BaseModel):
    id: int
    asset_id: int
    asset: str
    finding_id: int | None
    governance_area: str
    rbi_aligned_area: str
    sebi_aligned_area: str
    ifsca_aligned_area: str
    mapping_type: str
    rationale: str
    evidence: str
    disclaimer: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationGovernanceRead(BaseModel):
    organization_id: int
    disclaimer: str
    mappings: list[GovernanceMappingRead]
