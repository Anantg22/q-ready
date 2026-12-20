from pathlib import Path

from fastapi.testclient import TestClient

from app.api.organizations import remove_report_file
from app.config import get_settings


def test_delete_organization_removes_everything_under_it(
    client: TestClient, created_organization: dict, legacy_asset_payload: dict[str, str], organization_payload: dict
) -> None:
    org_id = created_organization["id"]
    asset = client.post(f"/api/organizations/{org_id}/assets", json=legacy_asset_payload).json()
    assert client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"}).status_code == 201
    vendor_body = {
        "name": "Acme CDN",
        "category": "CDN / WAF",
        "data_access": "Internal data",
        "criticality": "High",
        "supported_asset_ids": [asset["id"]],
    }
    vendor = client.post(
        f"/api/organizations/{org_id}/vendors",
        json=vendor_body,
    )
    assert vendor.status_code == 201
    report = client.post(f"/api/organizations/{org_id}/reports").json()
    report_path = Path(client.get(f"/api/reports/{report['id']}").json()["file_path"])
    assert report_path.exists()

    # A second organization must be left untouched.
    other = client.post("/api/organizations", json=organization_payload).json()
    other_asset = client.post(f"/api/organizations/{other['id']}/assets", json=legacy_asset_payload).json()

    response = client.delete(f"/api/organizations/{org_id}")

    assert response.status_code == 204
    assert client.get(f"/api/organizations/{org_id}").status_code == 404
    assert client.get(f"/api/assets/{asset['id']}").status_code == 404
    assert client.get(f"/api/reports/{report['id']}").status_code == 404
    assert client.put(f"/api/vendors/{vendor.json()['id']}", json=vendor_body).status_code == 404
    assert not report_path.exists()
    assert client.get(f"/api/assets/{other_asset['id']}").status_code == 200
    assert [org["id"] for org in client.get("/api/organizations").json()] == [other["id"]]


def test_delete_missing_organization_returns_404(client: TestClient) -> None:
    assert client.delete("/api/organizations/999999").status_code == 404


def test_report_file_outside_report_folder_is_never_deleted(tmp_path: Path) -> None:
    outside = tmp_path / "not-a-report.pdf"
    outside.write_bytes(b"keep me")
    assert not outside.resolve().is_relative_to(Path(get_settings().report_output_dir).resolve())

    remove_report_file(str(outside))

    assert outside.exists()
