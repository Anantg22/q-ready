from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Organization, Report
from app.reports import create_report, report_to_response
from app.schemas.report import ReportRead


router = APIRouter(tags=["reports"])


@router.post("/organizations/{organization_id}/reports", response_model=ReportRead, status_code=status.HTTP_201_CREATED)
def generate_organization_report(organization_id: int, db: Session = Depends(get_db)) -> dict:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    report = create_report(db, organization)
    return report_to_response(report)


@router.get("/organizations/{organization_id}/reports", response_model=list[ReportRead])
def list_organization_reports(organization_id: int, db: Session = Depends(get_db)) -> list[dict]:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    reports = db.query(Report).filter(Report.organization_id == organization_id).order_by(Report.created_at.desc()).all()
    return [report_to_response(report) for report in reports]


@router.get("/reports/{report_id}", response_model=ReportRead)
def get_report(report_id: int, db: Session = Depends(get_db)) -> dict:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    return report_to_response(report)


@router.get("/reports/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)) -> FileResponse:
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
    path = Path(report.file_path)
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file not found")
    return FileResponse(path, media_type="application/pdf", filename=path.name)
