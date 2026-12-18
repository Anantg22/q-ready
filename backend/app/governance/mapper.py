from dataclasses import dataclass

from app.governance.mapping_config import GOVERNANCE_DISCLAIMER, GOVERNANCE_MAPPING_CONFIG
from app.models import Asset, Finding
from app.scoring.risk_engine import RiskAssessment


@dataclass(frozen=True)
class GovernanceAlignment:
    asset_id: int
    asset: str
    finding_id: int | None
    governance_area: str
    rbi_aligned_area: str
    sebi_aligned_area: str
    ifsca_aligned_area: str
    mapping_type: str
    rationale: str
    evidence: str
    disclaimer: str = GOVERNANCE_DISCLAIMER


def _config_for_finding(finding: Finding) -> dict[str, str]:
    text = f"{finding.category} {finding.title}".lower()
    if "tls" in text or "protocol" in text:
        return GOVERNANCE_MAPPING_CONFIG["protocol"]
    if "cipher" in text or "forward secrecy" in text or "dh" in text:
        return GOVERNANCE_MAPPING_CONFIG["cipher"]
    if "certificate" in text or "signature" in text or "rsa" in text:
        return GOVERNANCE_MAPPING_CONFIG["certificate"]
    return GOVERNANCE_MAPPING_CONFIG["risk"]


def _alignment(asset: Asset, finding_id: int | None, config_key: str, rationale: str, evidence: str) -> GovernanceAlignment:
    config = GOVERNANCE_MAPPING_CONFIG[config_key]
    return GovernanceAlignment(
        asset_id=asset.id,
        asset=asset.asset_name or asset.hostname,
        finding_id=finding_id,
        governance_area=config["governance_area"],
        rbi_aligned_area=config["rbi_aligned_area"],
        sebi_aligned_area=config["sebi_aligned_area"],
        ifsca_aligned_area=config["ifsca_aligned_area"],
        mapping_type="Potential alignment area",
        rationale=rationale,
        evidence=evidence,
    )


def map_governance(asset: Asset, findings: list[Finding], assessment: RiskAssessment) -> list[GovernanceAlignment]:
    mappings: list[GovernanceAlignment] = []
    for finding in findings:
        config = _config_for_finding(finding)
        mappings.append(GovernanceAlignment(
            asset_id=asset.id,
            asset=asset.asset_name or asset.hostname,
            finding_id=finding.id,
            governance_area=config["governance_area"],
            rbi_aligned_area=config["rbi_aligned_area"],
            sebi_aligned_area=config["sebi_aligned_area"],
            ifsca_aligned_area=config["ifsca_aligned_area"],
            mapping_type="Potential alignment area",
            rationale=f"Finding severity {finding.severity} may inform financial-sector technology-risk and cryptographic-control review.",
            evidence=finding.evidence,
        ))

    if assessment.hndl.level in {"High", "Critical"} or asset.data_sensitivity in {"Confidential", "Highly Confidential"}:
        mappings.append(_alignment(asset, None, "hndl", assessment.hndl.rationale, "; ".join(assessment.hndl.contributing_evidence)))
    if assessment.crypto_classification.quantum_sensitive_public_key:
        mappings.append(_alignment(asset, None, "vendor", "Quantum-sensitive public-key dependencies may require vendor roadmap review and migration coordination.", "; ".join(assessment.crypto_classification.evidence)))
    if assessment.risk_label in {"High", "Critical"}:
        mappings.append(_alignment(asset, None, "risk", assessment.rationale, f"Asset risk label: {assessment.risk_label}; score: {assessment.total_score}."))
    if asset.business_criticality in {"High", "Critical"}:
        mappings.append(_alignment(asset, None, "continuity", "Critical cryptographic dependencies can affect continuity planning for important financial services.", f"Business criticality: {asset.business_criticality}."))

    unique: list[GovernanceAlignment] = []
    seen: set[tuple[int | None, str, str]] = set()
    for item in mappings:
        key = (item.finding_id, item.governance_area, item.evidence)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique
