from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ReportRead(BaseModel):
    id: int
    organization_id: int
    title: str
    report_type: str
    status: str
    file_path: str
    narrative_generator: str
    summary: str
    created_at: datetime
    download_url: str

    model_config = ConfigDict(from_attributes=True)
