from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Asset, Finding, RiskScore, ScanResult
from app.scanners import DemoScanner, OpenSSLScanner
from app.schemas.asset import AssetRead
from app.schemas.risk import CryptoClassificationRead, HndlAssessmentRead, MoscaAssessmentRead, RiskScoreRead
from app.schemas.scan import FindingRead, ScanRequest, ScanResultRead, ScannerName
from app.scoring import assess_asset_risk
from app.services.finding_normalizer import normalize_findings


router = APIRouter(prefix="/assets", tags=["assets"])


@router.get("/{asset_id}", response_model=AssetRead)
def get_asset(asset_id: int, db: Session = Depends(get_db)) -> Asset:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


@router.post("/{asset_id}/scan", response_model=ScanResultRead, status_code=status.HTTP_201_CREATED)
async def scan_asset(asset_id: int, payload: ScanRequest | None = None, db: Session = Depends(get_db)) -> ScanResult:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    request = payload or ScanRequest()
    scanner = DemoScanner() if request.scanner == ScannerName.demo else OpenSSLScanner()
    target = asset.hostname or asset.url
    scanner_result = await scanner.scan(target)

    db_scan_result = ScanResult(
        asset_id=asset_id,
        scanner=scanner_result.scanner,
        scan_status=scanner_result.scan_status,
        started_at=scanner_result.started_at,
        completed_at=scanner_result.completed_at,
        raw_output=scanner_result.raw_for_storage(),
        normalized_output=scanner_result.normalized_for_storage(),
        error_message=scanner_result.error_message,
    )
    db.add(db_scan_result)
    db.flush()

    if scanner_result.scan_status == "completed":
        for normalized_finding in normalize_findings(scanner_result.normalized_output):
            db.add(Finding(
                asset_id=asset_id,
                scan_result_id=db_scan_result.id,
                category=normalized_finding.category,
                title=normalized_finding.title,
                description=normalized_finding.description,
                severity=normalized_finding.severity,
                evidence=normalized_finding.evidence,
                recommendation=normalized_finding.recommendation,
                quantum_relevance=normalized_finding.quantum_relevance,
            ))

    db.commit()
    db.refresh(db_scan_result)
    return db_scan_result


@router.get("/{asset_id}/scan-status", response_model=ScanResultRead)
def get_asset_scan_status(asset_id: int, db: Session = Depends(get_db)) -> ScanResult:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    scan_result = latest_scan_for_asset(db, asset_id)
    if scan_result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No scan result found for asset")
    return scan_result


@router.get("/{asset_id}/findings", response_model=list[FindingRead])
def get_asset_findings(asset_id: int, db: Session = Depends(get_db)) -> list[Finding]:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    return findings_for_asset(db, asset_id)


@router.get("/{asset_id}/risk", response_model=RiskScoreRead)
def get_asset_risk(asset_id: int, db: Session = Depends(get_db)) -> dict:
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    findings = findings_for_asset(db, asset_id)
    latest_scan = latest_scan_for_asset(db, asset_id)
    assessment = assess_asset_risk(asset, findings, latest_scan)
    risk_score = RiskScore(
        asset_id=asset_id,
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
    db.commit()
    db.refresh(risk_score)
    return risk_response(risk_score, assessment)


def findings_for_asset(db: Session, asset_id: int) -> list[Finding]:
    """Findings from the latest completed scan. Older scans stay stored as history but no longer count.

    A failed scan proves nothing was fixed, so the last completed scan's findings still stand after one.
    """
    completed_scan = (
        db.query(ScanResult)
        .filter(ScanResult.asset_id == asset_id, ScanResult.scan_status == "completed")
        .order_by(ScanResult.started_at.desc(), ScanResult.id.desc())
        .first()
    )
    if completed_scan is None:
        return []
    return (
        db.query(Finding)
        .filter(Finding.scan_result_id == completed_scan.id)
        .order_by(Finding.created_at.desc())
        .all()
    )


def latest_scan_for_asset(db: Session, asset_id: int) -> ScanResult | None:
    return (
        db.query(ScanResult)
        .filter(ScanResult.asset_id == asset_id)
        .order_by(ScanResult.started_at.desc(), ScanResult.id.desc())
        .first()
    )


def risk_response(risk_score: RiskScore, assessment) -> dict:
    return {
        "id": risk_score.id,
        "asset_id": risk_score.asset_id,
        "internet_exposure_score": risk_score.internet_exposure_score,
        "crypto_weakness_score": risk_score.crypto_weakness_score,
        "confidentiality_horizon_score": risk_score.confidentiality_horizon_score,
        "business_criticality_score": risk_score.business_criticality_score,
        "crypto_agility_score": risk_score.crypto_agility_score,
        "total_score": risk_score.total_score,
        "risk_label": risk_score.risk_label,
        "rationale": risk_score.rationale,
        "created_at": risk_score.created_at,
        "crypto_classification": CryptoClassificationRead(**assessment.crypto_classification.__dict__),
        "hndl": HndlAssessmentRead(**assessment.hndl.__dict__),
        "mosca": MoscaAssessmentRead(**assessment.mosca.__dict__),
        "scan_evidence": assessment.scan_evidence,
    }