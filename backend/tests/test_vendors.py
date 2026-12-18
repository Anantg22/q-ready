from fastapi.testclient import TestClient

from app.models import Vendor
from app.vendors import assess_vendor

PQ_SCAN = {"pq_key_exchange": {"status": "pq_hybrid_default"}, "key_exchange_group": "X25519MLKEM768"}
CLASSICAL_SCAN = {"pq_key_exchange": {"status": "classical_only"}, "key_exchange_group": "X25519"}


def make_vendor(**overrides) -> Vendor:
    values = {
        "id": 1, "organization_id": 1, "name": "Acme Gateway", "category": "Payment gateway",
        "service_endpoint": "gw.acme.example", "data_access": "Payment data", "criticality": "Critical",
        "supported_asset_ids": [10], "pq_roadmap": "Unknown", "pq_target_year": None,
        "hybrid_tls_support": "Unknown", "pq_signature_support": "Unknown", "cbom_provided": False,
        "crypto_agility_clause": False, "contract_renewal_year": None, "scan_status": None, "latest_scan": None,
    }
    values.update(overrides)
    return Vendor(**values)


DEADLINES = {10: ("Payments API", 2028), 11: ("Website", 2029)}


def test_late_vendor_target_blocks_dependent_asset() -> None:
    result = assess_vendor(make_vendor(pq_roadmap="Published", pq_target_year=2031), DEADLINES)

    assert result.status == "Blocking"
    assert result.required_by_year == 2028
    assert result.deadline_gap_years == 3
    assert "Payments API" in result.required_by_source
    assert result.actions[0].title == "Escalate late vendor PQ target"
    assert result.actions[0].priority == "Critical"


def test_earliest_linked_asset_sets_the_deadline_and_default_is_2029() -> None:
    assert assess_vendor(make_vendor(supported_asset_ids=[11, 10]), DEADLINES).required_by_year == 2028
    unlinked = assess_vendor(make_vendor(supported_asset_ids=[]), DEADLINES)
    assert unlinked.required_by_year == 2029
    assert "Q-SAFE" in unlinked.required_by_source


def test_scan_contradicting_attestation_is_flagged() -> None:
    vendor = make_vendor(hybrid_tls_support="Yes", pq_roadmap="Published", pq_target_year=2027, pq_signature_support="Yes",
                         cbom_provided=True, crypto_agility_clause=True, scan_status="completed", latest_scan=CLASSICAL_SCAN)
    result = assess_vendor(vendor, DEADLINES)

    assert result.contradictions
    assert result.status != "Ready"
    assert result.evidence_basis == "Verified by scan + attested"
    titles = [action.title for action in result.actions]
    assert "Resolve attestation contradicted by scan" in titles
    assert "Ask vendor to enable hybrid key exchange" in titles


def test_verified_pq_vendor_is_ready() -> None:
    vendor = make_vendor(pq_roadmap="Published", pq_target_year=2027, hybrid_tls_support="Yes", pq_signature_support="Planned",
                         cbom_provided=True, crypto_agility_clause=True, scan_status="completed", latest_scan=PQ_SCAN)
    result = assess_vendor(vendor, DEADLINES)

    assert result.status == "Ready"
    assert result.score == 35 + 15 + 20 + 10 + 5 + 5 + 5
    assert result.actions == []


def test_sensitive_vendor_without_roadmap_blocks() -> None:
    result = assess_vendor(make_vendor(pq_roadmap="None"), DEADLINES)
    assert result.status == "Blocking"
    assert result.evidence_basis == "Self-attested only"
    assert "Request a post-quantum roadmap" in [action.title for action in result.actions]


def test_vendor_api_lifecycle(client: TestClient, created_organization: dict, created_asset: dict) -> None:
    org_id = created_organization["id"]
    base = {"name": "Edge CDN", "category": "CDN / WAF", "service_endpoint": "pq-cdn.example", "data_access": "Customer personal data",
            "criticality": "High", "supported_asset_ids": [created_asset["id"]], "pq_roadmap": "Published", "pq_target_year": 2026,
            "hybrid_tls_support": "Yes", "pq_signature_support": "Planned", "cbom_provided": True, "crypto_agility_clause": True}
    created = client.post(f"/api/organizations/{org_id}/vendors", json=base)
    assert created.status_code == 201
    vendor = created.json()
    assert vendor["assessment"]["scan_pq_status"] == "not scanned"

    late = client.post(f"/api/organizations/{org_id}/vendors", json=dict(base, name="Core Banking Co", category="Core banking",
                                                                          service_endpoint=None, data_access="Payment data", pq_target_year=2032)).json()
    assert late["assessment"]["status"] == "Blocking"

    scanned = client.post(f"/api/vendors/{vendor['id']}/scan", json={"scanner": "demo"}).json()
    assert scanned["scan_status"] == "completed"
    assert scanned["key_exchange_group"] == "X25519MLKEM768"
    assert scanned["assessment"]["scan_pq_status"] == "pq_hybrid_default"

    portfolio = client.get(f"/api/organizations/{org_id}/vendors").json()
    assert portfolio["vendor_count"] == 2
    assert portfolio["blocking_vendors"] == ["Core Banking Co"]
    assert portfolio["vendors"][0]["name"] == "Core Banking Co"

    moved = client.put(f"/api/vendors/{vendor['id']}", json=dict(base, service_endpoint="other.example")).json()
    assert moved["scan_status"] is None
    assert moved["assessment"]["scan_pq_status"] == "not scanned"

    assert client.post(f"/api/vendors/{late['id']}/scan", json={"scanner": "demo"}).status_code == 422
    assert client.post(f"/api/organizations/{org_id}/vendors", json=dict(base, supported_asset_ids=[9999])).status_code == 422
    assert client.delete(f"/api/vendors/{late['id']}").status_code == 204
    assert client.get(f"/api/organizations/{org_id}/vendors").json()["vendor_count"] == 1
    assert client.get("/api/organizations/9999/vendors").status_code == 404


def test_vendors_appear_in_cbom_and_report(client: TestClient, created_organization: dict, created_asset: dict) -> None:
    org_id = created_organization["id"]
    vendor = client.post(f"/api/organizations/{org_id}/vendors", json={
        "name": "Switch Co", "category": "Payment messaging", "data_access": "Payment data", "criticality": "Critical",
        "supported_asset_ids": [created_asset["id"]], "pq_roadmap": "None"}).json()

    bom = client.get(f"/api/organizations/{org_id}/cbom").json()
    service = bom["services"][0]
    assert service["bom-ref"] == f"vendor/{vendor['id']}"
    assert {"name": "q-ready:vendor_status", "value": "Blocking"} in service["properties"]
    deps = {d["ref"]: d["dependsOn"] for d in bom["dependencies"]}
    assert f"vendor/{vendor['id']}" in deps[f"asset/{created_asset['id']}"]

    assert client.post(f"/api/organizations/{org_id}/reports").status_code == 201
