from fastapi.testclient import TestClient


def test_cbom_export_lists_assets_and_crypto(client: TestClient, created_organization: dict, legacy_asset_payload: dict[str, str]) -> None:
    org_id = created_organization["id"]
    legacy = client.post(f"/api/organizations/{org_id}/assets", json=legacy_asset_payload).json()
    pq_payload = dict(legacy_asset_payload, hostname="pq-demo.example", url="https://pq-demo.example", asset_name="PQ API")
    pq = client.post(f"/api/organizations/{org_id}/assets", json=pq_payload).json()
    for asset in (legacy, pq):
        assert client.post(f"/api/assets/{asset['id']}/scan", json={"scanner": "demo"}).status_code == 201

    response = client.get(f"/api/organizations/{org_id}/cbom")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.cyclonedx+json")
    bom = response.json()

    assert bom["bomFormat"] == "CycloneDX"
    assert bom["specVersion"] == "1.6"
    by_ref = {component["bom-ref"]: component for component in bom["components"]}
    names = {component["name"] for component in bom["components"]}
    assert {"X25519MLKEM768", "3DES", "RSA-1024", "ECDSA P-256", "AES-256-GCM"} <= names

    hybrid = next(c for c in bom["components"] if c["name"] == "X25519MLKEM768")
    assert hybrid["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"] == 3
    rsa = next(c for c in bom["components"] if c["name"] == "RSA-1024")
    assert rsa["cryptoProperties"]["algorithmProperties"]["nistQuantumSecurityLevel"] == 0

    pq_app = by_ref[f"asset/{pq['id']}"]
    props = {p["name"]: p["value"] for p in pq_app["properties"]}
    assert props["q-ready:pq_key_exchange_status"] == "pq_hybrid_default"
    assert props["q-ready:mosca_status"]
    deps = {d["ref"]: d["dependsOn"] for d in bom["dependencies"]}
    assert hybrid["bom-ref"] in deps[f"asset/{pq['id']}"]
    assert all(ref in by_ref for refs in deps.values() for ref in refs)


def test_cbom_unknown_org_returns_404(client: TestClient) -> None:
    assert client.get("/api/organizations/9999/cbom").status_code == 404
