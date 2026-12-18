from fastapi.testclient import TestClient


def test_create_organization(client: TestClient, organization_payload: dict[str, str]) -> None:
    response = client.post("/api/organizations", json=organization_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["id"] > 0
    assert body["name"] == "Acme Fintech"
    assert body["organization_type"] == "Fintech"
    assert body["industry"] == "Digital Lending"


def test_retrieve_organization(client: TestClient, created_organization: dict) -> None:
    response = client.get(f"/api/organizations/{created_organization['id']}")

    assert response.status_code == 200
    assert response.json()["name"] == "Acme Fintech"


def test_create_asset(client: TestClient, created_organization: dict, asset_payload: dict[str, str]) -> None:
    response = client.post(f"/api/organizations/{created_organization['id']}/assets", json=asset_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["organization_id"] == created_organization["id"]
    assert body["asset_name"] == "Public Lending API"
    assert body["asset_type"] == "API"
    assert body["confidentiality_horizon"] == "5+ years"


def test_invalid_asset_returns_validation_error(client: TestClient, created_organization: dict, asset_payload: dict[str, str]) -> None:
    payload = asset_payload.copy()
    payload["url"] = "not-a-url"
    payload["asset_type"] = "Server"

    response = client.post(f"/api/organizations/{created_organization['id']}/assets", json=payload)

    assert response.status_code == 422


def test_asset_for_nonexistent_organization_returns_404(client: TestClient, asset_payload: dict[str, str]) -> None:
    response = client.post("/api/organizations/999999/assets", json=asset_payload)

    assert response.status_code == 404
    assert response.json()["detail"] == "Organization not found"


def test_retrieving_assets_for_organization(client: TestClient, created_organization: dict, created_asset: dict) -> None:
    response = client.get(f"/api/organizations/{created_organization['id']}/assets")

    assert response.status_code == 200
    assets = response.json()
    assert len(assets) == 1
    assert assets[0]["hostname"] == "api.acmefin.example"


def test_retrieve_asset(client: TestClient, created_asset: dict) -> None:
    response = client.get(f"/api/assets/{created_asset['id']}")

    assert response.status_code == 200
    assert response.json()["asset_name"] == "Public Lending API"