from datetime import UTC, datetime

from app.models import Asset, Finding, ScanResult
from app.scoring import aggregate_organization_score, assess_asset_risk, classify_crypto, risk_label_for_score, score_crypto_weakness
from app.scoring.hndl import assess_hndl


def make_asset(**overrides) -> Asset:
    values = {
        "id": 1,
        "organization_id": 1,
        "hostname": "api.fintech.example",
        "url": "https://api.fintech.example",
        "asset_name": "Fintech API",
        "asset_type": "API",
        "data_sensitivity": "Highly Confidential",
        "confidentiality_horizon": "5+ years",
        "business_criticality": "Critical",
        "internet_exposure": "Public",
        "crypto_agility_readiness": "Unknown",
        "status": "Active",
    }
    values.update(overrides)
    return Asset(**values)


def make_finding(title: str, severity: str = "High", evidence: str = "Observed evidence") -> Finding:
    return Finding(
        id=1,
        asset_id=1,
        scan_result_id=1,
        category="TLS",
        title=title,
        description=f"{title} description",
        severity=severity,
        evidence=evidence,
        recommendation="Fix configuration.",
        quantum_relevance="Indirect",
    )


def make_scan(normalized_output: dict) -> ScanResult:
    return ScanResult(
        id=1,
        asset_id=1,
        scanner="demo",
        scan_status="completed",
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
        raw_output={},
        normalized_output=normalized_output,
        error_message=None,
    )


def test_all_risk_label_boundaries() -> None:
    assert risk_label_for_score(0) == "Low"
    assert risk_label_for_score(29) == "Low"
    assert risk_label_for_score(30) == "Moderate"
    assert risk_label_for_score(59) == "Moderate"
    assert risk_label_for_score(60) == "High"
    assert risk_label_for_score(79) == "High"
    assert risk_label_for_score(80) == "Critical"
    assert risk_label_for_score(100) == "Critical"


def test_weighting_formula_for_critical_fintech_asset() -> None:
    asset = make_asset()
    assessment = assess_asset_risk(asset, [], None)

    expected = 100 * 0.25 + 10 * 0.25 + 100 * 0.20 + 100 * 0.15 + 100 * 0.15
    assert assessment.total_score == expected
    assert assessment.risk_label == "High"


def test_low_risk_modern_internal_asset() -> None:
    asset = make_asset(
        data_sensitivity="Public",
        confidentiality_horizon="Less than 1 year",
        business_criticality="Low",
        internet_exposure="Internal",
        crypto_agility_readiness="High",
    )
    assessment = assess_asset_risk(asset, [], None)

    assert assessment.total_score == 15.0
    assert assessment.risk_label == "Low"


def test_crypto_weakness_modern_tls_low() -> None:
    assert score_crypto_weakness([]) == 10


def test_crypto_weakness_legacy_tls_high() -> None:
    score = score_crypto_weakness([
        make_finding("TLS 1.0 detected", "High", "Observed protocol: TLSv1.0"),
        make_finding("Missing forward secrecy", "High", "Forward secrecy observed: False"),
    ])

    assert score >= 75


def test_crypto_weakness_deprecated_cipher_critical_floor() -> None:
    score = score_crypto_weakness([make_finding("RC4 cipher suite detected", "Critical", "Observed cipher suite: RC4-SHA")])

    assert score == 90


def test_crypto_classification_separates_modern_legacy_and_quantum_sensitive() -> None:
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.2", "TLSv1.3"],
        "cipher_suite": "ECDHE-RSA-AES256-GCM-SHA384",
        "certificate": {"signature_algorithm": "sha256WithRSAEncryption", "public_key_algorithm": "rsaEncryption", "public_key_size": 2048},
        "key_exchange": "ECDHE-RSA",
        "deprecated_crypto": [],
    })

    classification = classify_crypto(scan, [])

    assert "TLSv1.3" in classification.modern_classical
    assert "AES" in classification.modern_classical
    assert "RSA" in classification.quantum_sensitive_public_key
    assert classification.legacy_deprecated == []


def test_classical_public_key_is_not_current_weakness_by_itself() -> None:
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.3"],
        "cipher_suite": "TLS_AES_256_GCM_SHA384",
        "certificate": {"signature_algorithm": "sha256WithRSAEncryption", "public_key_algorithm": "rsaEncryption", "public_key_size": 2048},
        "key_exchange": "TLSv1.3 key schedule",
        "deprecated_crypto": [],
    })
    assessment = assess_asset_risk(make_asset(), [], scan)

    assert assessment.crypto_weakness_score == 10
    assert "RSA" in assessment.crypto_classification.quantum_sensitive_public_key


def test_inferred_static_key_exchange_does_not_create_rsa_evidence() -> None:
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.2"],
        "cipher_suite": "AES256-GCM-SHA384",
        "certificate": {"signature_algorithm": "ecdsa-with-SHA256", "public_key_algorithm": "id-ecPublicKey", "public_key_size": 256},
        "key_exchange": "RSA or static key exchange inferred from cipher suite",
        "deprecated_crypto": [],
    })

    classification = classify_crypto(scan, [])

    assert "RSA" not in classification.quantum_sensitive_public_key
    assert "ECDSA" in classification.quantum_sensitive_public_key or "ECDSA/ECDH" in classification.quantum_sensitive_public_key


def test_hndl_high_for_public_sensitive_long_horizon_classical_crypto() -> None:
    asset = make_asset()
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.2"],
        "cipher_suite": "ECDHE-RSA-AES256-GCM-SHA384",
        "certificate": {"public_key_algorithm": "rsaEncryption"},
        "key_exchange": "ECDHE-RSA",
    })
    classification = classify_crypto(scan, [])

    hndl = assess_hndl(asset, classification, 100, 100, 100)

    assert hndl.level == "Critical"
    assert "could potentially collect encrypted traffic now" in hndl.rationale
    assert any("Quantum-sensitive public-key cryptography observed: True" == item for item in hndl.contributing_evidence)


def test_hndl_capped_without_quantum_sensitive_public_key() -> None:
    asset = make_asset()
    classification = classify_crypto(make_scan({"cipher_suite": "TLS_AES_256_GCM_SHA384"}), [])

    hndl = assess_hndl(asset, classification, 100, 100, 100)

    assert hndl.level in {"Low", "Moderate"}
    assert hndl.score <= 49


def test_organization_score_uses_risk_weighted_aggregation() -> None:
    total, label, rationale = aggregate_organization_score([20, 50, 85])
    expected = round((20 * 1.0 + 50 * 1.2 + 85 * 2.0) / (1.0 + 1.2 + 2.0), 2)

    assert total == expected
    assert label == "Moderate"
    assert "risk-weighted average" in rationale


def test_cloudflare_style_modern_tls_story() -> None:
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.2", "TLSv1.3"],
        "negotiated_tls_version": "TLSv1.3",
        "cipher_suite": "TLS_AES_256_GCM_SHA384",
        "certificate": {"signature_algorithm": "ecdsa-with-SHA256", "public_key_algorithm": "id-ecPublicKey", "public_key_size": 256},
        "key_exchange": "ECDHE-ECDSA",
        "deprecated_crypto": [],
    })

    assessment = assess_asset_risk(make_asset(
        data_sensitivity="Confidential",
        confidentiality_horizon="1-5 years",
        business_criticality="High",
        crypto_agility_readiness="Unknown",
    ), [], scan)

    assert assessment.crypto_weakness_score == 10
    assert assessment.crypto_classification.legacy_deprecated == []
    assert "ECDSA" in assessment.crypto_classification.quantum_sensitive_public_key or "ECDSA/ECDH" in assessment.crypto_classification.quantum_sensitive_public_key
    assert "RSA" not in assessment.crypto_classification.quantum_sensitive_public_key
    assert assessment.hndl.level == "Moderate"
    assert assessment.hndl.score <= 59
    assert any("Quantum-sensitive public-key cryptography observed: True" == item for item in assessment.hndl.contributing_evidence)
    assert any("Legacy/deprecated cryptography observed: False" == item for item in assessment.hndl.contributing_evidence)


def test_badssl_tls_1_0_story_has_high_weakness_and_remediation() -> None:
    finding = make_finding("TLS 1.0 detected", "High", "Observed protocol: TLSv1.0")
    assessment = assess_asset_risk(make_asset(), [finding], make_scan({"observed_tls_versions": ["TLSv1.0"], "deprecated_crypto": ["TLSv1.0"]}))

    assert assessment.crypto_weakness_score >= 75
    assert assessment.crypto_classification.legacy_deprecated == ["TLSv1.0"]
    assert "Classical public-key cryptography is treated as future migration exposure" in assessment.rationale


def test_badssl_3des_story_has_high_weakness_and_remediation() -> None:
    finding = make_finding("3DES cipher suite detected", "High", "Observed cipher suite: DES-CBC3-SHA")
    assessment = assess_asset_risk(make_asset(), [finding], make_scan({"cipher_suite": "DES-CBC3-SHA", "deprecated_crypto": ["3DES"]}))

    assert assessment.crypto_weakness_score >= 75
    assert "3DES" in assessment.crypto_classification.legacy_deprecated


def test_pq_hybrid_key_exchange_removes_hndl_exposure() -> None:
    from app.roadmap.generator import generate_roadmap_items

    base = {
        "observed_tls_versions": ["TLSv1.3"],
        "negotiated_tls_version": "TLSv1.3",
        "cipher_suite": "TLS_AES_256_GCM_SHA384",
        "certificate": {"signature_algorithm": "ecdsa-with-SHA256", "public_key_algorithm": "id-ecPublicKey", "public_key_size": 256},
        "deprecated_crypto": [],
    }
    pq_scan = make_scan({**base, "key_exchange": "X25519MLKEM768", "key_exchange_group": "X25519MLKEM768",
                         "pq_key_exchange": {"status": "pq_hybrid_default", "default_group": "X25519MLKEM768"}})
    classical_scan = make_scan({**base, "key_exchange": "X25519, 253 bits", "key_exchange_group": "X25519",
                                "pq_key_exchange": {"status": "classical_only", "default_group": "X25519"}})
    asset = make_asset()

    pq = assess_asset_risk(asset, [], pq_scan)
    classical = assess_asset_risk(asset, [], classical_scan)

    assert pq.crypto_classification.post_quantum_key_exchange == ["X25519MLKEM768"]
    assert not pq.crypto_classification.hndl_exposed
    assert "ECDH/ECDHE" not in pq.crypto_classification.quantum_sensitive_public_key
    assert pq.hndl.level == "Low"
    assert "ML-KEM" in pq.hndl.rationale

    assert classical.crypto_classification.hndl_exposed
    assert "ECDH/ECDHE" in classical.crypto_classification.quantum_sensitive_public_key
    assert classical.hndl.score > pq.hndl.score
    assert pq.confidentiality_horizon_score < classical.confidentiality_horizon_score
    assert pq.total_score < classical.total_score
    assert "post-quantum hybrid key exchange protects recorded traffic" in pq.rationale

    pq_titles = {item.title for item in generate_roadmap_items(asset, [], pq)}
    classical_titles = {item.title for item in generate_roadmap_items(asset, [], classical)}
    assert "Plan post-quantum certificates (ML-DSA)" in pq_titles
    assert "Enable hybrid post-quantum key exchange" not in pq_titles
    assert "Enable hybrid post-quantum key exchange" in classical_titles
    assert "Pilot post-quantum cryptography" not in pq_titles
    assert "Pilot post-quantum cryptography" in classical_titles
