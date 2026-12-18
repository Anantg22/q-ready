from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class VendorCategory(str, Enum):
    cdn = "CDN / WAF"
    payment_gateway = "Payment gateway"
    core_banking = "Core banking"
    cloud = "Cloud provider"
    hsm = "HSM / key management"
    card_network = "Card network"
    kyc = "KYC / identity"
    messaging = "Payment messaging"
    saas = "SaaS"
    other = "Other"


class DataAccess(str, Enum):
    none = "None"
    internal = "Internal data"
    personal = "Customer personal data"
    payment = "Payment data"


class Criticality(str, Enum):
    low = "Low"
    medium = "Medium"
    high = "High"
    critical = "Critical"


class Roadmap(str, Enum):
    published = "Published"
    private = "Shared privately"
    none = "None"
    unknown = "Unknown"


class Support(str, Enum):
    yes = "Yes"
    planned = "Planned"
    no = "No"
    unknown = "Unknown"


class VendorCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    category: VendorCategory
    service_endpoint: str | None = Field(default=None, max_length=255)
    data_access: DataAccess
    criticality: Criticality
    supported_asset_ids: list[int] = Field(default_factory=list)
    pq_roadmap: Roadmap = Roadmap.unknown
    pq_target_year: int | None = Field(default=None, ge=2024, le=2050)
    hybrid_tls_support: Support = Support.unknown
    pq_signature_support: Support = Support.unknown
    cbom_provided: bool = False
    crypto_agility_clause: bool = False
    contract_renewal_year: int | None = Field(default=None, ge=2024, le=2060)
    notes: str | None = Field(default=None, max_length=2000)


class VendorActionRead(BaseModel):
    priority: str
    title: str
    description: str


class VendorAssessmentRead(BaseModel):
    score: int
    status: str
    evidence_basis: str
    scan_pq_status: str
    required_by_year: int
    required_by_source: str
    deadline_gap_years: int | None
    contradictions: list[str]
    rationale: list[str]
    actions: list[VendorActionRead]


class VendorRead(VendorCreate):
    id: int
    organization_id: int
    category: str
    data_access: str
    criticality: str
    pq_roadmap: str
    hybrid_tls_support: str
    pq_signature_support: str
    scanner: str | None
    scan_status: str | None
    scan_error: str | None
    scanned_at: datetime | None
    key_exchange_group: str | None = None
    created_at: datetime
    updated_at: datetime
    assessment: VendorAssessmentRead

    model_config = ConfigDict(from_attributes=True)


class VendorPortfolioRead(BaseModel):
    organization_id: int
    vendor_count: int
    status_counts: dict[str, int]
    blocking_vendors: list[str]
    vendors: list[VendorRead]
