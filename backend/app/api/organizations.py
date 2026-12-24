import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.assets import findings_for_asset, latest_scan_for_asset, risk_response
from app.cbom import build_cbom
from app.config import get_settings
from app.database import get_db
from app.governance import GOVERNANCE_DISCLAIMER, map_governance
from app.models import Asset, Finding, GovernanceMapping, Organization, Report, RiskScore, RoadmapItem, Vendor
from app.roadmap import generate_roadmap_items
from app.schemas.asset import AssetCreate, AssetRead
from app.schemas.organization import OrganizationCreate, OrganizationRead
from app.schemas.governance import OrganizationGovernanceRead
from app.schemas.risk import OrganizationRiskRead
from app.schemas.roadmap import OrganizationRoadmapRead
from app.schemas.scan import FindingRead
from app.scoring import aggregate_organization_score, assess_asset_risk


router = APIRouter(prefix="/organizations", tags=["organizations"])
logger = logging.getLogger(__name__)


@router.post("", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
def create_organization(payload: OrganizationCreate, db: Session = Depends(get_db)) -> Organization:
    organization = Organization(
        name=payload.name,
        organization_type=payload.organization_type.value,
        industry=payload.industry,
    )
    db.add(organization)
    db.commit()
    db.refresh(organization)
    return organization


@router.get("", response_model=list[OrganizationRead])
def list_organizations(db: Session = Depends(get_db)) -> list[Organization]:
    return db.query(Organization).order_by(Organization.created_at.desc()).all()


@router.get("/{organization_id}", response_model=OrganizationRead)
def get_organization(organization_id: int, db: Session = Depends(get_db)) -> Organization:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return organization



def remove_report_file(file_path: str) -> None:
    """Delete a generated PDF, but only if it lies inside the configured report folder."""
    report_dir = Path(get_settings().report_output_dir).resolve()
    path = Path(file_path).resolve()
    if not path.is_relative_to(report_dir):
        logger.warning("Not deleting report file outside %s: %s", report_dir, path)
        return
    path.unlink(missing_ok=True)


@router.delete("/{organization_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_organization(organization_id: int, db: Session = Depends(get_db)) -> Response:
    """Delete an organization with its assets, scans, findings, scores, roadmap, vendors and reports."""
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    reports = db.query(Report).filter(Report.organization_id == organization_id).all()
    report_files = [report.file_path for report in reports]
    for report in reports:
        db.delete(report)
    db.delete(organization)  # assets and vendors (and everything under assets) cascade
    db.commit()
    for file_path in report_files:  # after commit, so a failed delete never leaves rows pointing at missing files
        try:
            remove_report_file(file_path)
        except OSError as exc:
            logger.warning("Could not delete report file %s: %s", file_path, exc)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/{organization_id}/assets", response_model=AssetRead, status_code=status.HTTP_201_CREATED)
def create_asset(
    organization_id: int,
    payload: AssetCreate,
    db: Session = Depends(get_db),
) -> Asset:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    asset = Asset(
        organization_id=organization_id,
        hostname=payload.hostname,
        url=str(payload.url),
        asset_name=payload.asset_name,
        asset_type=payload.asset_type.value,
        data_sensitivity=payload.data_sensitivity.value,
        confidentiality_horizon=payload.confidentiality_horizon.value,
        business_criticality=payload.business_criticality.value,
        internet_exposure=payload.internet_exposure.value,
        crypto_agility_readiness=payload.crypto_agility_readiness.value,
        status=payload.status,
    )
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return asset


@router.get("/{organization_id}/assets", response_model=list[AssetRead])
def list_assets_for_organization(organization_id: int, db: Session = Depends(get_db)) -> list[Asset]:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    return assets_for_organization(db, organization_id)


@router.get("/{organization_id}/findings", response_model=list[FindingRead])
def get_organization_findings(organization_id: int, db: Session = Depends(get_db)) -> list[Finding]:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    findings = [
        finding
        for asset in assets_for_organization(db, organization_id)
        for finding in findings_for_asset(db, asset.id)
    ]
    return sorted(findings, key=lambda finding: finding.created_at, reverse=True)


@router.get("/{organization_id}/risk", response_model=OrganizationRiskRead)
def get_organization_risk(organization_id: int, db: Session = Depends(get_db)) -> dict:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    asset_responses = []
    asset_totals = []
    for asset in assets_for_organization(db, organization_id):
        assessment = assess_asset_risk(asset, findings_for_asset(db, asset.id), latest_scan_for_asset(db, asset.id))
        risk_score = RiskScore(
            asset_id=asset.id,
            internet_exposure_score=assessment.internet_exposure_score,
            crypto_weakness_score=assessment.crypto_weakness_score,
            confidentiality_horizon_score=assessment.confidentiality_horizon_score,
            business_criticality_score=assessment.business_criticality_score,
            crypto_agility_score=assessment.crypto_agility_score,
            total_score=assessment.total_score,
            risk_label=assessment.risk_label,
            rationale=assessment.rationale,
        )
        db.add(risk_score)
        db.flush()
        asset_totals.append(assessment.total_score)
        asset_responses.append(risk_response(risk_score, assessment))

    total_score, risk_label, rationale = aggregate_organization_score(asset_totals)
    db.commit()
    return {
        "organization_id": organization_id,
        "total_score": total_score,
        "risk_label": risk_label,
        "rationale": rationale,
        "asset_count": len(asset_responses),
        "asset_scores": asset_responses,
    }


@router.get("/{organization_id}/roadmap", response_model=OrganizationRoadmapRead)
def get_organization_roadmap(organization_id: int, db: Session = Depends(get_db)) -> dict:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    assets = assets_for_organization(db, organization_id)
    asset_ids = [asset.id for asset in assets]
    if asset_ids:
        db.query(RoadmapItem).filter(RoadmapItem.asset_id.in_(asset_ids)).delete(synchronize_session=False)

    response_items = []
    for asset in assets:
        findings = findings_for_asset(db, asset.id)
        assessment = assess_asset_risk(asset, findings, latest_scan_for_asset(db, asset.id))
        for action in generate_roadmap_items(asset, findings, assessment):
            row = RoadmapItem(
                asset_id=action.asset_id,
                priority=action.priority,
                timeframe=action.timeframe,
                title=action.title,
                description=action.description,
                rationale=action.rationale,
                impact=action.impact,
                effort=action.effort,
                status=action.status,
            )
            db.add(row)
            db.flush()
            response_items.append({
                "id": row.id,
                "asset_id": row.asset_id,
                "asset": action.asset,
                "priority": row.priority,
                "timeframe": row.timeframe,
                "title": row.title,
                "description": row.description,
                "rationale": row.rationale,
                "impact": row.impact,
                "effort": row.effort,
                "status": row.status,
                "created_at": row.created_at,
            })
    db.commit()
    return {"organization_id": organization_id, "items": response_items}


@router.get("/{organization_id}/governance", response_model=OrganizationGovernanceRead)
def get_organization_governance(organization_id: int, db: Session = Depends(get_db)) -> dict:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    assets = assets_for_organization(db, organization_id)
    asset_ids = [asset.id for asset in assets]
    if asset_ids:
        db.query(GovernanceMapping).filter(GovernanceMapping.asset_id.in_(asset_ids)).delete(synchronize_session=False)

    response_mappings = []
    for asset in assets:
        findings = findings_for_asset(db, asset.id)
        assessment = assess_asset_risk(asset, findings, latest_scan_for_asset(db, asset.id))
        for alignment in map_governance(asset, findings, assessment):
            row = GovernanceMapping(
                asset_id=alignment.asset_id,
                finding_id=alignment.finding_id,
                governance_area=alignment.governance_area,
                rbi_aligned_area=alignment.rbi_aligned_area,
                sebi_aligned_area=alignment.sebi_aligned_area,
                ifsca_aligned_area=alignment.ifsca_aligned_area,
                mapping_type=alignment.mapping_type,
                rationale=alignment.rationale,
                evidence=alignment.evidence,
                disclaimer=alignment.disclaimer,
            )
            db.add(row)
            db.flush()
            response_mappings.append({
                "id": row.id,
                "asset_id": row.asset_id,
                "asset": alignment.asset,
                "finding_id": row.finding_id,
                "governance_area": row.governance_area,
                "rbi_aligned_area": row.rbi_aligned_area,
                "sebi_aligned_area": row.sebi_aligned_area,
                "ifsca_aligned_area": row.ifsca_aligned_area,
                "mapping_type": row.mapping_type,
                "rationale": row.rationale,
                "evidence": row.evidence,
                "disclaimer": row.disclaimer,
                "created_at": row.created_at,
            })
    db.commit()
    return {"organization_id": organization_id, "disclaimer": GOVERNANCE_DISCLAIMER, "mappings": response_mappings}


@router.get("/{organization_id}/cbom")
def get_organization_cbom(organization_id: int, db: Session = Depends(get_db)) -> JSONResponse:
    """Cryptography Bill of Materials for the organization's assessed assets (CycloneDX 1.6)."""
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    entries = []
    for asset in assets_for_organization(db, organization_id):
        findings = findings_for_asset(db, asset.id)
        scan = latest_scan_for_asset(db, asset.id)
        entries.append((asset, scan, assess_asset_risk(asset, findings, scan)))
    from app.api.vendors import asset_deadlines, vendor_response  # local import avoids a router import cycle

    deadlines = asset_deadlines(db, organization_id)
    vendors = [vendor_response(vendor, deadlines) for vendor in db.query(Vendor).filter(Vendor.organization_id == organization_id).all()]
    return JSONResponse(
        build_cbom(organization, entries, vendors),
        media_type="application/vnd.cyclonedx+json",
        headers={"Content-Disposition": f'attachment; filename="q-ready-cbom-org-{organization_id}.cdx.json"'},
    )


def assets_for_organization(db: Session, organization_id: int) -> list[Asset]:
    return (
        db.query(Asset)
        .filter(Asset.organization_id == organization_id)
        .order_by(Asset.created_at.desc())
        .all()
    )