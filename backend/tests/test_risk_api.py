from fastapi.testclient import TestClient


def fintech_asset_payload(hostname: str, *, exposure: str, horizon: str, criticality: str, agility: str) -> dict[str, str]:
    return {
        "hostname": hostname,
        "url": f"https://{hostname}",
        "asset_name": hostname,
        "asset_type": "API",
        "data_sensitivity": "Highly Confidential",
        "confidentiality_horizon": horizon,
        "business_criticality": criticality,
        "internet_exposure": exposure,
        "crypto_agility_readiness": agility,
        "status": "Active",
    }


def test_asset_risk_api_after_demo_scan(client: TestClient, created_asset: dict) -> None:
    scan_response = client.post(f"/api/assets/{created_asset['id']}/scan", json={"scanner": "demo"})
    assert scan_response.status_code == 201

    response = client.get(f"/api/assets/{created_asset['id']}/risk")

    assert response.status_code == 200
    body = response.json()
    assert body["asset_id"] == created_asset["id"]
    assert body["total_score"] > 0
    assert body["risk_label"] in {"Low", "Moderate", "High", "Critical"}
    assert "crypto_classification" in body
    assert "hndl" in body


def test_realistic_fintech_organization_risk(client: TestClient, created_organization: dict) -> None:
    assets = [
        fintech_asset_payload("legacy-api.fintech.example", exposure="Public", horizon="5+ years", criticality="Critical", agility="Unknown"),
        fintech_asset_payload("partner-api.fintech.example", exposure="Partner", horizon="1\u20135 years", criticality="High", agility="Medium"),
        fintech_asset_payload("internal-status.fintech.example", exposure="Internal", horizon="Less than 1 year", criticality="Low", agility="High"),
    ]
    created_assets = []
    for payload in assets:
        response = client.post(f"/api/organizations/{created_organization['id']}/assets", json=payload)
        assert response.status_code == 201
        created_assets.append(response.json())

    for asset in created_assets:
        scan_response = client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"})
        assert scan_response.status_code == 201

    response = client.get(f"/api/organizations/{created_organization['id']}/risk")

    assert response.status_code == 200
    body = response.json()
    assert body["organization_id"] == created_organization["id"]
    assert body["asset_count"] == 3
    assert body["total_score"] >= 30
    assert "risk-weighted average" in body["rationale"]
    assert len(body["asset_scores"]) == 3


def test_asset_risk_nonexistent_asset_returns_404(client: TestClient) -> None:
    response = client.get("/api/assets/999999/risk")

    assert response.status_code == 404
    assert response.json()["detail"] == "Asset not found"


def test_organization_risk_nonexistent_org_returns_404(client: TestClient) -> None:
    response = client.get("/api/organizations/999999/risk")

    assert response.status_code == 404
    assert response.json()["detail"] == "Organization not found"


def test_risk_says_whether_a_current_scan_backs_the_score(client, created_asset, monkeypatch) -> None:
    risk_url = f"/api/assets/{created_asset['id']}/risk"
    scan_url = f"/api/assets/{created_asset['id']}/scan"

    unscanned = client.get(risk_url).json()
    assert unscanned["scan_evidence"] == "not_scanned"
    assert "provisional" in unscanned["rationale"]

    client.post(scan_url, json={"scanner": "demo"})
    scanned = client.get(risk_url).json()
    assert scanned["scan_evidence"] == "current"
    assert "provisional" not in scanned["rationale"]

    async def unreachable(args, input_text=None):
        return 1, "connect: unreachable"

    monkeypatch.setattr("app.scanners.openssl.run_openssl", unreachable)
    assert client.post(scan_url, json={"scanner": "openssl"}).json()["scan_status"] == "failed"
    failed = client.get(risk_url).json()
    assert failed["scan_evidence"] == "failed"
    assert "latest scan failed" in failed["rationale"]
    assert client.post(f"/api/organizations/{created_asset['organization_id']}/reports").status_code == 201
