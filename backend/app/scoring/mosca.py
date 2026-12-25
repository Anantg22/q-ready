"""Migration deadlines from Mosca's inequality.

Mosca's inequality: if X + Y > Z, data is at risk, where
  X = years the data must stay confidential (shelf life),
  Y = years needed to migrate the system to quantum-safe cryptography,
  Z = years until a cryptographically relevant quantum computer (CRQC) exists.

Rearranged, migration must start by year (threat_year - X - Y). Z is not knowable, so Q-Ready uses
a configurable planning assumption anchored on published timelines rather than a prediction:
NIST IR 8547 (draft) deprecates RSA/ECC in 2030 and disallows them in 2035. News coverage of RBI's Q-SAFE
report (Dec 2026) describes a proposed, non-binding goal of PQC adoption in the financial sector by 2029.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from app.models import Asset
from app.scoring.crypto_classification import CryptoClassification

DEFAULT_THREAT_YEAR = 2035
REGULATORY_TARGET_YEAR = 2029

# X: how long data handled by the asset must stay secret.
SHELF_LIFE_YEARS = {
    "Less than 1 year": 1,
    "1\u20135 years": 5,
    "1-5 years": 5,
    "5+ years": 10,
}
# Y: how long a migration is likely to take, from the asset's crypto-agility readiness.
MIGRATION_YEARS = {
    "High": 1,
    "Medium": 2,
    "Low": 4,
    "Unknown": 5,
}


@dataclass(frozen=True)
class MoscaAssessment:
    shelf_life_years: int
    migration_years: int
    threat_year: int
    regulatory_target_year: int
    start_by_year: int
    complete_by_year: int
    years_remaining: int
    status: str
    applies_to: str
    rationale: str


def assess_mosca(
    asset: Asset,
    crypto_classification: CryptoClassification,
    threat_year: int = DEFAULT_THREAT_YEAR,
    current_year: int | None = None,
) -> MoscaAssessment:
    current_year = current_year or datetime.now(UTC).year
    shelf_life = SHELF_LIFE_YEARS.get(asset.confidentiality_horizon, 5)
    migration = MIGRATION_YEARS.get(asset.crypto_agility_readiness, 5)

    if crypto_classification.has_post_quantum_key_exchange:
        # Recorded traffic is already protected, so shelf life no longer matters.
        # What remains is moving authentication (certificates and signatures) before the threat year.
        applies_to = "authentication"
        effective_shelf_life = 0
    else:
        applies_to = "confidentiality"
        effective_shelf_life = shelf_life

    complete_by = min(threat_year - effective_shelf_life, REGULATORY_TARGET_YEAR if applies_to == "confidentiality" else threat_year)
    start_by = complete_by - migration
    years_remaining = start_by - current_year

    if years_remaining < 0:
        status = "Overdue"
    elif years_remaining <= 1:
        status = "Start now"
    elif years_remaining <= 3:
        status = "Plan now"
    else:
        status = "On track"

    if applies_to == "confidentiality":
        rationale = (
            f"Mosca's inequality: data must stay secret for {shelf_life} years (X) and migration takes about "
            f"{migration} years (Y). Against a planning threat year of {threat_year} (Z), migration must be complete "
            f"by {threat_year - shelf_life}; the planning cap of {REGULATORY_TARGET_YEAR}, the reported non-binding RBI Q-SAFE goal, applies if earlier. "
            f"Completing by {complete_by} means starting by {start_by}."
        )
    else:
        rationale = (
            f"Key exchange is already post-quantum, so traffic recorded today stays confidential. Remaining work is "
            f"authentication: certificates and signatures must move to post-quantum algorithms before {threat_year}. "
            f"At about {migration} years of migration effort, start by {start_by}."
        )

    return MoscaAssessment(
        shelf_life_years=shelf_life,
        migration_years=migration,
        threat_year=threat_year,
        regulatory_target_year=REGULATORY_TARGET_YEAR,
        start_by_year=start_by,
        complete_by_year=complete_by,
        years_remaining=years_remaining,
        status=status,
        applies_to=applies_to,
        rationale=rationale,
    )
