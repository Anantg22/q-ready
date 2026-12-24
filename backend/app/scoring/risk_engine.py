from dataclasses import dataclass

from app.config import get_settings
from app.models import Asset, Finding, ScanResult
from app.scoring.crypto_classification import CryptoClassification, classify_crypto
from app.scoring.hndl import HndlAssessment, assess_hndl
from app.scoring.mosca import MoscaAssessment, assess_mosca


INTERNET_EXPOSURE_SCORES = {
    "Public": 100,
    "Restricted": 70,
    "Partner": 40,
    "Internal": 10,
}
CONFIDENTIALITY_HORIZON_SCORES = {
    "Less than 1 year": 20,
    "1\u20135 years": 60,
    "1-5 years": 60,
    "5+ years": 100,
}
BUSINESS_CRITICALITY_SCORES = {
    "Low": 20,
    "Medium": 50,
    "High": 75,
    "Critical": 100,
}
CRYPTO_AGILITY_RISK_SCORES = {
    "High": 20,
    "Medium": 50,
    "Low": 80,
    "Unknown": 100,
}
SEVERITY_FLOORS = {
    "Low": 25,
    "Medium": 50,
    "High": 75,
    "Critical": 90,
}
FINDING_WEIGHTS = {
    "TLS 1.0 detected": 35,
    "TLS 1.1 detected": 25,
    "3DES cipher suite detected": 35,
    "RC4 cipher suite detected": 50,
    "SHA-1 certificate signature detected": 30,
    "Weak RSA public key detected": 35,
    "Weak DH parameters detected": 35,
    "Missing forward secrecy": 25,
}
RISK_LABEL_WEIGHTS = {
    "Low": 1.0,
    "Moderate": 1.2,
    "High": 1.6,
    "Critical": 2.0,
}


@dataclass(frozen=True)
class RiskAssessment:
    internet_exposure_score: float
    crypto_weakness_score: float
    confidentiality_horizon_score: float
    business_criticality_score: float
    crypto_agility_score: float
    total_score: float
    risk_label: str
    rationale: str
    crypto_classification: CryptoClassification
    hndl: HndlAssessment
    mosca: MoscaAssessment
    scan_evidence: str  # current, failed or not_scanned


def scan_evidence_status(latest_scan: ScanResult | None) -> str:
    if latest_scan is None:
        return "not_scanned"
    return "current" if latest_scan.scan_status == "completed" else "failed"


SCAN_EVIDENCE_NOTES = {
    "current": "",
    "failed": " The latest scan failed, so this score is provisional: it does not reflect the endpoint's current TLS configuration.",
    "not_scanned": " This asset has not been scanned, so this score is provisional: it is based only on the asset details entered.",
}


def risk_label_for_score(score: float) -> str:
    if score < 30:
        return "Low"
    if score < 60:
        return "Moderate"
    if score < 80:
        return "High"
    return "Critical"


def score_crypto_weakness(findings: list[Finding]) -> float:
    if not findings:
        return 10
    score = 10
    for finding in findings:
        score += FINDING_WEIGHTS.get(finding.title, 0)
        score = max(score, SEVERITY_FLOORS.get(finding.severity, 0))
    return float(min(score, 100))


def assess_asset_risk(asset: Asset, findings: list[Finding], latest_scan: ScanResult | None, threat_year: int | None = None) -> RiskAssessment:
    internet_exposure_score = float(INTERNET_EXPOSURE_SCORES.get(asset.internet_exposure, 50))
    crypto_weakness_score = score_crypto_weakness(findings)
    confidentiality_horizon_score = float(CONFIDENTIALITY_HORIZON_SCORES.get(asset.confidentiality_horizon, 50))
    business_criticality_score = float(BUSINESS_CRITICALITY_SCORES.get(asset.business_criticality, 50))
    crypto_agility_score = float(CRYPTO_AGILITY_RISK_SCORES.get(asset.crypto_agility_readiness, 100))
    crypto_classification = classify_crypto(latest_scan, findings)
    horizon_note = ""
    if crypto_classification.has_post_quantum_key_exchange:
        # A long confidentiality horizon is risky because of harvest-now-decrypt-later. With ML-KEM hybrid key
        # exchange negotiated by default, recorded traffic stays confidential, so the horizon adds minimal risk.
        confidentiality_horizon_score = min(confidentiality_horizon_score, CONFIDENTIALITY_HORIZON_SCORES["Less than 1 year"])
        horizon_note = " Confidentiality horizon risk is reduced because post-quantum hybrid key exchange protects recorded traffic."

    total_score = round(
        internet_exposure_score * 0.25
        + crypto_weakness_score * 0.25
        + confidentiality_horizon_score * 0.20
        + business_criticality_score * 0.15
        + crypto_agility_score * 0.15,
        2,
    )
    risk_label = risk_label_for_score(total_score)
    scan_evidence = scan_evidence_status(latest_scan)
    hndl = assess_hndl(
        asset=asset,
        crypto_classification=crypto_classification,
        confidentiality_horizon_score=confidentiality_horizon_score,
        internet_exposure_score=internet_exposure_score,
        crypto_agility_score=crypto_agility_score,
    )
    rationale = (
        f"Weighted deterministic score: internet exposure {internet_exposure_score} * 25%, "
        f"cryptographic weakness {crypto_weakness_score} * 25%, confidentiality horizon {confidentiality_horizon_score} * 20%, "
        f"business criticality {business_criticality_score} * 15%, crypto agility risk {crypto_agility_score} * 15%. "
        f"Classical public-key cryptography is treated as future migration exposure, not as currently broken."
        f"{horizon_note}{SCAN_EVIDENCE_NOTES[scan_evidence]}"
    )
    return RiskAssessment(
        internet_exposure_score=internet_exposure_score,
        crypto_weakness_score=crypto_weakness_score,
        confidentiality_horizon_score=confidentiality_horizon_score,
        business_criticality_score=business_criticality_score,
        crypto_agility_score=crypto_agility_score,
        total_score=total_score,
        risk_label=risk_label,
        rationale=rationale,
        crypto_classification=crypto_classification,
        hndl=hndl,
        mosca=assess_mosca(asset, crypto_classification, threat_year or get_settings().quantum_threat_year),
        scan_evidence=scan_evidence,
    )


def aggregate_organization_score(asset_scores: list[float]) -> tuple[float, str, str]:
    """Risk-weighted average: high and critical assets receive larger multipliers.

    Weight by asset label: Low=1.0, Moderate=1.2, High=1.6, Critical=2.0.
    This preserves influence from every asset while preventing a large number of low-risk
    assets from hiding a small number of high-risk public systems.
    """
    if not asset_scores:
        return 0.0, "Low", "No assets with risk scores were available."
    weighted_total = 0.0
    total_weight = 0.0
    for score in asset_scores:
        label = risk_label_for_score(score)
        weight = RISK_LABEL_WEIGHTS[label]
        weighted_total += score * weight
        total_weight += weight
    total = round(weighted_total / total_weight, 2)
    label = risk_label_for_score(total)
    rationale = "Organization score uses a risk-weighted average with Low=1.0, Moderate=1.2, High=1.6, Critical=2.0 asset multipliers."
    return total, label, rationale