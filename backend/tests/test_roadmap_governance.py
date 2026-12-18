from fastapi.testclient import TestClient

from app.governance import GOVERNANCE_DISCLAIMER, GOVERNANCE_MAPPING_CONFIG
from app.roadmap import generate_roadmap_items
from app.scoring.risk_engine import assess_asset_risk
from tests.test_risk_engine import make_asset, make_finding, make_scan


def test_roadmap_engine_prioritizes_legacy_tls_and_deprecated_ciphers() -> None:
    asset = make_asset(confidentiality_horizon="5+ years", crypto_agility_readiness="Unknown")
    findings = [
        make_finding("TLS 1.0 detected", "High", "Observed protocol: TLSv1.0"),
        make_finding("3DES cipher suite detected", "High", "Observed cipher suite: DES-CBC3-SHA"),
    ]
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.0", "TLSv1.2"],
        "negotiated_tls_version": "TLSv1.0",
        "cipher_suite": "DES-CBC3-SHA",
        "key_exchange": "RSA",
        "certificate": {"public_key_algorithm": "rsaEncryption", "signature_algorithm": "sha256WithRSAEncryption"},
    })
    assessment = assess_asset_risk(asset, findings, scan)

    items = generate_roadmap_items(asset, findings, assessment)
    titles = {item.title for item in items}

    assert "Disable deprecated TLS versions" in titles
    assert "Remove weak or deprecated cipher suites" in titles
    assert "Identify systems containing long-lived sensitive data" in titles
    assert {"Immediate", "Short Term", "Medium Term", "Long Term"}.issubset({item.timeframe for item in items})


def test_roadmap_engine_keeps_modern_classical_as_migration_exposure_not_legacy_fix() -> None:
    asset = make_asset(confidentiality_horizon="5+ years", crypto_agility_readiness="Medium")
    scan = make_scan({
        "observed_tls_versions": ["TLSv1.2", "TLSv1.3"],
        "negotiated_tls_version": "TLSv1.3",
        "cipher_suite": "TLS_AES_256_GCM_SHA384",
        "key_exchange": "ECDHE",
        "certificate": {"public_key_algorithm": "id-ecPublicKey", "signature_algorithm": "ecdsa-with-SHA256"},
    })
    assessment = assess_asset_risk(asset, [], scan)

    items = generate_roadmap_items(asset, [], assessment)
    titles = {item.title for item in items}

    assert "Disable deprecated TLS versions" not in titles
    assert "Remove weak or deprecated cipher suites" not in titles
    assert "Identify RSA and ECC dependencies" in titles
    assert "Pilot post-quantum cryptography" in titles


def test_organization_roadmap_api_returns_persisted_prioritized_items(client: TestClient, created_organization: dict, legacy_asset_payload: dict[str, str]) -> None:
    create_asset = client.post(f"/api/organizations/{created_organization['id']}/assets", json=legacy_asset_payload)
    assert create_asset.status_code == 201
    asset = create_asset.json()
    scan = client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"})
    assert scan.status_code == 201

    response = client.get(f"/api/organizations/{created_organization['id']}/roadmap")

    assert response.status_code == 200
    body = response.json()
    assert body["organization_id"] == created_organization["id"]
    assert body["items"]
    first = body["items"][0]
    assert {"priority", "timeframe", "asset", "title", "description", "rationale", "impact", "effort", "status"}.issubset(first)
    assert any(item["timeframe"] == "Immediate" and "TLS" in item["title"] for item in body["items"])


def test_governance_api_uses_careful_alignment_language(client: TestClient, created_organization: dict, legacy_asset_payload: dict[str, str]) -> None:
    create_asset = client.post(f"/api/organizations/{created_organization['id']}/assets", json=legacy_asset_payload)
    assert create_asset.status_code == 201
    asset = create_asset.json()
    scan = client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"})
    assert scan.status_code == 201

    response = client.get(f"/api/organizations/{created_organization['id']}/governance")

    assert response.status_code == 200
    body = response.json()
    assert body["disclaimer"] == GOVERNANCE_DISCLAIMER
    assert body["mappings"]
    joined = " ".join(str(value) for mapping in body["mappings"] for value in mapping.values())
    assert "Potential alignment area" in joined
    assert "Compliant" not in joined
    assert "Certified" not in joined
    assert "Regulator approved" not in joined
    assert any(mapping["governance_area"] == "cryptographic controls" for mapping in body["mappings"])


def test_governance_mapping_config_is_externalized() -> None:
    assert "protocol" in GOVERNANCE_MAPPING_CONFIG
    assert GOVERNANCE_MAPPING_CONFIG["protocol"]["governance_area"] == "cryptographic controls"
    assert GOVERNANCE_DISCLAIMER.startswith("Q-Ready provides an assessment")
