from dataclasses import dataclass

from app.models import Asset
from app.scoring.crypto_classification import CryptoClassification


DATA_SENSITIVITY_RISK = {
    "Public": 10,
    "Internal": 30,
    "Confidential": 70,
    "Highly Confidential": 100,
}


@dataclass(frozen=True)
class HndlAssessment:
    level: str
    score: float
    rationale: str
    contributing_evidence: list[str]
    recommended_action: str


def label_for_score(score: float) -> str:
    if score < 30:
        return "Low"
    if score < 60:
        return "Moderate"
    if score < 80:
        return "High"
    return "Critical"


def assess_hndl(
    asset: Asset,
    crypto_classification: CryptoClassification,
    confidentiality_horizon_score: float,
    internet_exposure_score: float,
    crypto_agility_score: float,
) -> HndlAssessment:
    sensitivity_score = DATA_SENSITIVITY_RISK.get(asset.data_sensitivity, 50)
    # HNDL is driven by key establishment: ML-KEM/hybrid key exchange removes the exposure.
    quantum_sensitive_score = 100 if crypto_classification.hndl_exposed else 20
    score = (
        internet_exposure_score * 0.25
        + sensitivity_score * 0.25
        + confidentiality_horizon_score * 0.25
        + quantum_sensitive_score * 0.15
        + crypto_agility_score * 0.10
    )
    has_quantum_sensitive = crypto_classification.hndl_exposed
    has_pq_key_exchange = crypto_classification.has_post_quantum_key_exchange
    has_legacy_crypto = bool(crypto_classification.legacy_deprecated)
    has_long_horizon = asset.confidentiality_horizon == "5+ years"
    has_high_sensitivity = asset.data_sensitivity == "Highly Confidential"

    if has_pq_key_exchange:
        score = min(score, 29)
    elif not has_quantum_sensitive:
        score = min(score, 49)
    elif not has_legacy_crypto and not has_long_horizon and not has_high_sensitivity:
        score = min(score, 59)
    elif not has_legacy_crypto and not has_long_horizon:
        score = min(score, 69)

    level = label_for_score(score)
    evidence = [
        f"Internet exposure: {asset.internet_exposure}",
        f"Data sensitivity: {asset.data_sensitivity}",
        f"Confidentiality horizon: {asset.confidentiality_horizon}",
        f"Crypto agility readiness: {asset.crypto_agility_readiness}",
        f"Quantum-sensitive public-key cryptography observed: {crypto_classification.has_quantum_sensitive_public_key}",
        f"HNDL-exposed (classical) key exchange: {has_quantum_sensitive}",
        f"Post-quantum key exchange: {', '.join(crypto_classification.post_quantum_key_exchange) or 'not observed'} (status: {crypto_classification.pq_key_exchange_status})",
        f"Legacy/deprecated cryptography observed: {has_legacy_crypto}",
        f"Crypto classification: {crypto_classification.summary}",
    ]
    rationale = (
        "Sensitive information protected today by classical public-key cryptography may have long-term "
        "confidentiality requirements. An attacker could potentially collect encrypted traffic now and "
        "attempt decryption in the future if sufficiently capable quantum computing becomes available."
    )
    if has_pq_key_exchange:
        rationale = (
            "Session keys are established with post-quantum hybrid key exchange (ML-KEM), so encrypted traffic "
            "recorded today should remain confidential against a future quantum attacker. Certificate signatures "
            "remain classical; that affects future authentication, not the confidentiality of recorded traffic."
        )
    if has_pq_key_exchange:
        action = "Keep hybrid ML-KEM key exchange enforced for all clients, and plan migration of certificates and signatures to ML-DSA as CA and browser support arrives."
    elif level == "Critical":
        action = "Prioritize cryptographic inventory, reduce long-lived sensitive data exposure, and plan migration to quantum-safe key establishment when standards and platform support are ready."
    elif level == "High":
        action = "Prioritize this asset in the cryptographic inventory and define a migration path for quantum-sensitive public-key dependencies."
    elif level == "Moderate":
        action = "Track this asset in the post-quantum migration inventory and improve crypto agility readiness."
    else:
        action = "Maintain inventory and reassess when cryptographic configuration or data sensitivity changes."

    return HndlAssessment(level=level, score=round(score, 2), rationale=rationale, contributing_evidence=evidence, recommended_action=action)