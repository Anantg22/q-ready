from fastapi.testclient import TestClient

from app.scanners.demo import DemoScanner


def titles(client: TestClient, url: str) -> list[str]:
    return sorted(finding["title"] for finding in client.get(url).json())


def test_rescans_replace_findings_and_fixed_problems_clear(
    client: TestClient, created_organization: dict, legacy_asset_payload: dict[str, str], monkeypatch
) -> None:
    org_url = f"/api/organizations/{created_organization['id']}"
    asset = client.post(f"{org_url}/assets", json=legacy_asset_payload).json()
    asset_url = f"/api/assets/{asset['id']}"

    client.post(f"{asset_url}/scan", json={"scanner": "demo"})
    first = titles(client, f"{asset_url}/findings")
    first_score = client.get(f"{asset_url}/risk").json()["total_score"]
    assert "TLS 1.0 detected" in first

    # Scanning an unchanged endpoint again changes nothing.
    client.post(f"{asset_url}/scan", json={"scanner": "demo"})
    assert titles(client, f"{asset_url}/findings") == first
    assert titles(client, f"{org_url}/findings") == first
    assert client.get(f"{asset_url}/risk").json()["total_score"] == first_score

    # A failed scan does not make known problems disappear.
    async def unreachable(args, input_text=None):
        return 1, "connect: unreachable"

    monkeypatch.setattr("app.scanners.openssl.run_openssl", unreachable)
    assert client.post(f"{asset_url}/scan", json={"scanner": "openssl"}).json()["scan_status"] == "failed"
    assert titles(client, f"{org_url}/findings") == first

    # Once the endpoint is fixed, a rescan clears the old findings and lowers the score.
    fixed_profile = DemoScanner()._profile_for_target("pq-gateway.demo.q-ready.local")
    monkeypatch.setattr(DemoScanner, "_profile_for_target", lambda self, target: fixed_profile)
    client.post(f"{asset_url}/scan", json={"scanner": "demo"})
    assert titles(client, f"{asset_url}/findings") == []
    assert titles(client, f"{org_url}/findings") == []
    assert client.get(f"{asset_url}/risk").json()["total_score"] < first_score
