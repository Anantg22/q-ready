from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class OrganizationType(str, Enum):
    bank = "Bank"
    nbfc = "NBFC"
    fintech = "Fintech"
    ifsc_entity = "IFSC Entity"
    other_financial_institution = "Other Financial Institution"


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    organization_type: OrganizationType
    industry: str = Field(min_length=1, max_length=128)


class OrganizationRead(BaseModel):
    id: int
    name: str
    organization_type: OrganizationType
    industry: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)