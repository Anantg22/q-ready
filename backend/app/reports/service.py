from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.api.assets import findings_for_asset, latest_scan_for_asset, risk_response
from app.api.organizations import assets_for_organization
from app.api.vendors import asset_deadlines, vendor_response
from app.config import get_settings
from app.governance import map_governance
from app.models import Finding, GovernanceMapping, Organization, Report, RoadmapItem, Vendor
from app.reports.narrative import narrative_generator_for
from app.reports.pdf import build_quantum_readiness_pdf
from app.roadmap import generate_roadmap_items
from app.scoring import aggregate_organization_score, assess_asset_risk


def _asset_name_map(assets) -> dict[int, str]:
    return {asset.id: asset.asset_name or asset.hostname for asset in assets}


def create_report(db: Session, organization: Organization) -> Report:
    settings = get_settings()
    assets = assets_for_organization(db, organization.id)
    names = _asset_name_map(assets)
    risks = []
    asset_totals = []
    all_findings: list[Finding] = []
    roadmap = []
    governance = []

    for asset in assets:
        findings = findings_for_asset(db, asset.id)
        all_findings.extend(findings)
        assessment = assess_asset_risk(asset, findings, latest_scan_for_asset(db, asset.id))
        asset_totals.append(assessment.total_score)
        risk_payload = risk_response(type("TransientRisk", (), {
            "id": 0,
            "asset_id": asset.id,
            "internet_exposure_score": assessment.internet_exposure_score,
            "crypto_weakness_score": assessment.crypto_weakness_score,
            "confidentiality_horizon_score": assessment.confidentiality_horizon_score,
            "business_criticality_score": assessment.business_criticality_score,
            "crypto_agility_score": assessment.crypto_agility_score,
            "total_score": assessment.total_score,
            "risk_label": assessment.risk_label,
            "rationale": assessment.rationale,
            "created_at": datetime.now(UTC),
        })(), assessment)
        risk_payload["crypto_classification"] = risk_payload["crypto_classification"].model_dump()
        risk_payload["hndl"] = risk_payload["hndl"].model_dump()
        risk_payload["mosca"] = risk_payload["mosca"].model_dump()
        risk_payload["asset"] = names[asset.id]
        risks.append(risk_payload)
        roadmap.extend([action.__dict__ for action in generate_roadmap_items(asset, findings, assessment)])
        governance.extend([alignment.__dict__ for alignment in map_governance(asset, findings, assessment)])

    total_score, risk_label, risk_rationale = aggregate_organization_score(asset_totals)
    critical = sum(1 for finding in all_findings if finding.severity == "Critical")
    high = sum(1 for finding in all_findings if finding.severity == "High")
    hndl_exposed = sum(1 for risk in risks if risk["hndl"]["level"] in {"High", "Critical"})
    facts = {
        "organization": organization.name,
        "overall_score": total_score,
        "risk_label": risk_label,
        "asset_count": len(assets),
        "critical_findings": critical,
        "high_findings": high,
        "hndl_exposed_assets": hndl_exposed,
    }
    generator = narrative_generator_for(settings.openai_api_key)
    summary = generator.executive_summary(facts)

    findings_payload = [{
        "asset": names[finding.asset_id],
        "category": finding.category,
        "title": finding.title,
        "severity": finding.severity,
        "evidence": finding.evidence,
        "recommendation": finding.recommendation,
        "quantum_relevance": finding.quantum_relevance,
    } for finding in all_findings]

    deadlines = asset_deadlines(db, organization.id)
    vendors = [vendor_response(vendor, deadlines) for vendor in db.query(Vendor).filter(Vendor.organization_id == organization.id).all()]

    data = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "organization": {"name": organization.name, "organization_type": organization.organization_type, "industry": organization.industry},
        "overall_score": total_score,
        "risk_label": risk_label,
        "asset_count": len(assets),
        "critical_findings": critical,
        "high_findings": high,
        "hndl_exposed_assets": hndl_exposed,
        "risk_rationale": risk_rationale,
        "executive_summary": summary,
        "assets": [{
            "asset_name": asset.asset_name,
            "hostname": asset.hostname,
            "asset_type": asset.asset_type,
            "data_sensitivity": asset.data_sensitivity,
            "confidentiality_horizon": asset.confidentiality_horizon,
            "business_criticality": asset.business_criticality,
            "internet_exposure": asset.internet_exposure,
        } for asset in assets],
        "findings": findings_payload,
        "risks": risks,
        "roadmap": roadmap,
        "governance": governance,
        "vendors": vendors,
    }

    output_dir = Path(settings.report_output_dir)
    filename = f"q-ready-report-org-{organization.id}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}.pdf"
    file_path = output_dir / filename
    build_quantum_readiness_pdf(file_path, data)

    report = Report(
        organization_id=organization.id,
        title="Q-Ready Quantum Readiness Assessment",
        report_type="Quantum Readiness Assessment",
        status="Generated",
        file_path=str(file_path),
        narrative_generator=generator.name,
        summary=summary,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def report_to_response(report: Report) -> dict:
    return {
        "id": report.id,
        "organization_id": report.organization_id,
        "title": report.title,
        "report_type": report.report_type,
        "status": report.status,
        "file_path": report.file_path,
        "narrative_generator": report.narrative_generator,
        "summary": report.summary,
        "created_at": report.created_at,
        "download_url": f"/api/reports/{report.id}/download",
    }
