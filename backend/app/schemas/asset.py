from datetime import datetime
from enum import Enum

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field


class AssetType(str, Enum):
    website = "Website"
    api = "API"
    customer_portal = "Customer Portal"
    payment_gateway = "Payment Gateway"
    partner_api = "Partner API"
    other = "Other"


class DataSensitivity(str, Enum):
    public = "Public"
    internal = "Internal"
    confidential = "Confidential"
    highly_confidential = "Highly Confidential"


class ConfidentialityHorizon(str, Enum):
    less_than_one_year = "Less than 1 year"
    one_to_five_years = "1\u20135 years"
    five_plus_years = "5+ years"


class BusinessCriticality(str, Enum):
    low = "Low"
    medium = "Medium"
    high = "High"
    critical = "Critical"


class InternetExposure(str, Enum):
    public = "Public"
    restricted = "Restricted"
    partner = "Partner"
    internal = "Internal"


class CryptoAgilityReadiness(str, Enum):
    high = "High"
    medium = "Medium"
    low = "Low"
    unknown = "Unknown"


class AssetCreate(BaseModel):
    hostname: str = Field(min_length=1, max_length=255)
    url: AnyHttpUrl
    asset_name: str = Field(min_length=1, max_length=255)
    asset_type: AssetType
    data_sensitivity: DataSensitivity
    confidentiality_horizon: ConfidentialityHorizon
    business_criticality: BusinessCriticality
    internet_exposure: InternetExposure
    crypto_agility_readiness: CryptoAgilityReadiness
    status: str = Field(min_length=1, max_length=64)


class AssetRead(BaseModel):
    id: int
    organization_id: int
    hostname: str
    url: str
    asset_name: str
    asset_type: AssetType
    data_sensitivity: DataSensitivity
    confidentiality_horizon: ConfidentialityHorizon
    business_criticality: BusinessCriticality
    internet_exposure: InternetExposure
    crypto_agility_readiness: CryptoAgilityReadiness
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)