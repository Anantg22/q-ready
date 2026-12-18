from fastapi.testclient import TestClient


def test_generate_get_and_download_report(client: TestClient, created_organization: dict, legacy_asset_payload: dict[str, str]) -> None:
    create_asset = client.post(f"/api/organizations/{created_organization['id']}/assets", json=legacy_asset_payload)
    assert create_asset.status_code == 201
    asset = create_asset.json()
    scan = client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"})
    assert scan.status_code == 201

    response = client.post(f"/api/organizations/{created_organization['id']}/reports")

    assert response.status_code == 201
    report = response.json()
    assert report["title"] == "Q-Ready Quantum Readiness Assessment"
    assert report["narrative_generator"] == "deterministic"
    assert report["download_url"] == f"/api/reports/{report['id']}/download"
    assert "overall Q-Ready quantum risk score" in report["summary"]

    fetched = client.get(f"/api/reports/{report['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == report["id"]

    listing = client.get(f"/api/organizations/{created_organization['id']}/reports")
    assert listing.status_code == 200
    assert listing.json()[0]["id"] == report["id"]

    download = client.get(report["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF")
    assert len(download.content) > 2500


def test_report_for_nonexistent_organization_returns_404(client: TestClient) -> None:
    response = client.post("/api/organizations/999999/reports")
    assert response.status_code == 404


def test_report_download_for_missing_report_returns_404(client: TestClient) -> None:
    response = client.get("/api/reports/999999/download")
    assert response.status_code == 404
