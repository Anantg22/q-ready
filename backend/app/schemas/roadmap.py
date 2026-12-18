from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RoadmapItemRead(BaseModel):
    id: int
    asset_id: int
    priority: str
    timeframe: str
    asset: str
    title: str
    description: str
    rationale: str
    impact: str
    effort: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationRoadmapRead(BaseModel):
    organization_id: int
    items: list[RoadmapItemRead]
