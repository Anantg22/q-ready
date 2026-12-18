from app.scoring.crypto_classification import CryptoClassification
from app.scoring.mosca import assess_mosca
from tests.test_risk_engine import make_asset


def classification(pq: bool) -> CryptoClassification:
    return CryptoClassification(
        modern_classical=["TLSv1.3"],
        legacy_deprecated=[],
        quantum_sensitive_public_key=["ECDSA/ECDH"],
        evidence=[],
        summary="",
        post_quantum_key_exchange=["X25519MLKEM768"] if pq else [],
        pq_key_exchange_status="pq_hybrid_default" if pq else "classical_only",
    )


def test_long_lived_data_with_low_agility_is_overdue() -> None:
    asset = make_asset(confidentiality_horizon="5+ years", crypto_agility_readiness="Low")
    result = assess_mosca(asset, classification(pq=False), threat_year=2035, current_year=2026)

    # Threat year 2035 - 10 years shelf life = 2025, so the 2029 regulatory target does not help.
    assert result.complete_by_year == 2025
    assert result.start_by_year == 2021
    assert result.status == "Overdue"
    assert result.applies_to == "confidentiality"


def test_short_lived_data_is_capped_by_regulatory_target() -> None:
    asset = make_asset(confidentiality_horizon="Less than 1 year", crypto_agility_readiness="High")
    result = assess_mosca(asset, classification(pq=False), threat_year=2035, current_year=2026)

    assert result.complete_by_year == 2029
    assert result.start_by_year == 2028
    assert result.status == "Plan now"


def test_pq_key_exchange_shifts_deadline_to_authentication() -> None:
    asset = make_asset(confidentiality_horizon="5+ years", crypto_agility_readiness="Medium")
    result = assess_mosca(asset, classification(pq=True), threat_year=2035, current_year=2026)

    assert result.applies_to == "authentication"
    assert result.complete_by_year == 2035
    assert result.start_by_year == 2033
    assert result.status == "On track"
