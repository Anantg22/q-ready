from fastapi.testclient import TestClient


def test_demo_scan_creates_scan_result_and_findings(
    client: TestClient,
    created_organization: dict,
    legacy_asset_payload: dict[str, str],
) -> None:
    asset_response = client.post(f"/api/organizations/{created_organization['id']}/assets", json=legacy_asset_payload)
    asset = asset_response.json()

    scan_response = client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"})

    assert scan_response.status_code == 201
    scan = scan_response.json()
    assert scan["scanner"] == "demo"
    assert scan["scan_status"] == "completed"
    assert scan["normalized_output"]["negotiated_tls_version"] == "TLSv1.0"

    status_response = client.get(f"/api/assets/{asset['id']}/scan-status")
    assert status_response.status_code == 200
    assert status_response.json()["id"] == scan["id"]

    findings_response = client.get(f"/api/assets/{asset['id']}/findings")
    assert findings_response.status_code == 200
    findings = findings_response.json()
    assert any(finding["title"] == "TLS 1.0 detected" for finding in findings)
    assert all(finding["evidence"] for finding in findings)

    organization_findings_response = client.get(f"/api/organizations/{created_organization['id']}/findings")
    assert organization_findings_response.status_code == 200
    assert len(organization_findings_response.json()) == len(findings)


def test_modern_demo_scan_has_only_pq_readiness_finding(client: TestClient, created_asset: dict) -> None:
    scan_response = client.post(f"/api/assets/{created_asset['id']}/scan", json={"scanner": "demo"})
    assert scan_response.status_code == 201
    assert scan_response.json()["normalized_output"]["negotiated_tls_version"] == "TLSv1.3"

    findings_response = client.get(f"/api/assets/{created_asset['id']}/findings")
    assert findings_response.status_code == 200
    # Modern classical TLS has no present-day weaknesses; only the post-quantum readiness gap remains.
    assert [finding["title"] for finding in findings_response.json()] == ["Classical-only key exchange (HNDL exposure)"]


def test_scan_nonexistent_asset_returns_404(client: TestClient) -> None:
    response = client.post("/api/assets/999999/scan", json={"scanner": "demo"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Asset not found"