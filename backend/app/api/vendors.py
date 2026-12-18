from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.assets import findings_for_asset, latest_scan_for_asset
from app.database import get_db
from app.models import Asset, Organization, Vendor
from app.scanners import DemoScanner, OpenSSLScanner
from app.schemas.scan import ScanRequest, ScannerName
from app.schemas.vendor import VendorCreate, VendorPortfolioRead, VendorRead
from app.scoring import assess_asset_risk
from app.vendors import assess_vendor

router = APIRouter(tags=["vendors"])


def asset_deadlines(db: Session, organization_id: int) -> dict[int, tuple[str, int]]:
    """Asset id -> (name, Mosca complete-by year) for every asset in the organization."""
    deadlines = {}
    for asset in db.query(Asset).filter(Asset.organization_id == organization_id).all():
        assessment = assess_asset_risk(asset, findings_for_asset(db, asset.id), latest_scan_for_asset(db, asset.id))
        deadlines[asset.id] = (asset.asset_name, assessment.mosca.complete_by_year)
    return deadlines


def vendor_response(vendor: Vendor, deadlines: dict[int, tuple[str, int]]) -> dict:
    assessment = assess_vendor(vendor, deadlines)
    data = {column.name: getattr(vendor, column.name) for column in Vendor.__table__.columns if column.name != "latest_scan"}
    data["supported_asset_ids"] = list(vendor.supported_asset_ids or [])
    data["key_exchange_group"] = (vendor.latest_scan or {}).get("key_exchange_group")
    data["assessment"] = {**assessment.__dict__, "actions": [action.__dict__ for action in assessment.actions]}
    return data


def get_organization_or_404(db: Session, organization_id: int) -> Organization:
    organization = db.get(Organization, organization_id)
    if organization is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    return organization


def get_vendor_or_404(db: Session, vendor_id: int) -> Vendor:
    vendor = db.get(Vendor, vendor_id)
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found")
    return vendor


def validate_assets(db: Session, organization_id: int, asset_ids: list[int]) -> None:
    owned = {asset_id for (asset_id,) in db.query(Asset.id).filter(Asset.organization_id == organization_id).all()}
    unknown = sorted(set(asset_ids) - owned)
    if unknown:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Assets not in this organization: {unknown}")


def apply_payload(vendor: Vendor, payload: VendorCreate) -> None:
    for key, value in payload.model_dump().items():
        setattr(vendor, key, value.value if hasattr(value, "value") else value)
    vendor.supported_asset_ids = sorted(set(payload.supported_asset_ids))


@router.post("/organizations/{organization_id}/vendors", response_model=VendorRead, status_code=status.HTTP_201_CREATED)
def create_vendor(organization_id: int, payload: VendorCreate, db: Session = Depends(get_db)) -> dict:
    get_organization_or_404(db, organization_id)
    validate_assets(db, organization_id, payload.supported_asset_ids)
    vendor = Vendor(organization_id=organization_id)
    apply_payload(vendor, payload)
    db.add(vendor)
    db.commit()
    db.refresh(vendor)
    return vendor_response(vendor, asset_deadlines(db, organization_id))


@router.get("/organizations/{organization_id}/vendors", response_model=VendorPortfolioRead)
def list_vendors(organization_id: int, db: Session = Depends(get_db)) -> dict:
    get_organization_or_404(db, organization_id)
    deadlines = asset_deadlines(db, organization_id)
    vendors = db.query(Vendor).filter(Vendor.organization_id == organization_id).order_by(Vendor.created_at).all()
    responses = [vendor_response(vendor, deadlines) for vendor in vendors]
    responses.sort(key=lambda item: ({"Blocking": 0, "At risk": 1, "On track": 2, "Ready": 3}[item["assessment"]["status"]], item["assessment"]["score"]))
    counts: dict[str, int] = {"Blocking": 0, "At risk": 0, "On track": 0, "Ready": 0}
    for item in responses:
        counts[item["assessment"]["status"]] += 1
    return {
        "organization_id": organization_id,
        "vendor_count": len(responses),
        "status_counts": counts,
        "blocking_vendors": [item["name"] for item in responses if item["assessment"]["status"] == "Blocking"],
        "vendors": responses,
    }


@router.put("/vendors/{vendor_id}", response_model=VendorRead)
def update_vendor(vendor_id: int, payload: VendorCreate, db: Session = Depends(get_db)) -> dict:
    vendor = get_vendor_or_404(db, vendor_id)
    validate_assets(db, vendor.organization_id, payload.supported_asset_ids)
    endpoint_changed = payload.service_endpoint != vendor.service_endpoint
    apply_payload(vendor, payload)
    if endpoint_changed:
        # Scan evidence belongs to the old endpoint; drop it rather than attribute it to the new one.
        vendor.latest_scan, vendor.scan_status, vendor.scanner, vendor.scan_error, vendor.scanned_at = None, None, None, None, None
    db.commit()
    db.refresh(vendor)
    return vendor_response(vendor, asset_deadlines(db, vendor.organization_id))


@router.delete("/vendors/{vendor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vendor(vendor_id: int, db: Session = Depends(get_db)) -> Response:
    db.delete(get_vendor_or_404(db, vendor_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/vendors/{vendor_id}/scan", response_model=VendorRead)
async def scan_vendor(vendor_id: int, payload: ScanRequest | None = None, db: Session = Depends(get_db)) -> dict:
    vendor = get_vendor_or_404(db, vendor_id)
    if not vendor.service_endpoint:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Vendor has no service endpoint to scan")
    request = payload or ScanRequest()
    scanner = DemoScanner() if request.scanner == ScannerName.demo else OpenSSLScanner()
    result = await scanner.scan(vendor.service_endpoint)
    vendor.scanner = result.scanner
    vendor.scan_status = result.scan_status
    vendor.scan_error = result.error_message
    vendor.scanned_at = result.completed_at or datetime.now(UTC)
    vendor.latest_scan = result.normalized_output if result.scan_status == "completed" else None
    db.commit()
    db.refresh(vendor)
    return vendor_response(vendor, asset_deadlines(db, vendor.organization_id))
