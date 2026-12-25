"""Third-party post-quantum readiness.

RBI's Q-SAFE committee asks institutions to assess vendors' quantum-safe upgrade plans and to have suppliers
align with their clients' migration schedules. A bank cannot finish migrating a payment flow before the CDN,
payment gateway or core-banking vendor carrying it does.

Each vendor is assessed on two kinds of input, kept separate on purpose:
* Evidence: a TLS scan of the vendor's service endpoint (does it really negotiate ML-KEM hybrid key exchange?).
* Attestation: what the vendor says (roadmap, target year, hybrid TLS, PQ signatures, CBOM, contract clause).

The vendor's target year is checked against the earliest Mosca "complete by" year of the assets that depend
on it. A vendor that will be ready too late blocks the bank's own migration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.models import Vendor
from app.scoring.mosca import REGULATORY_TARGET_YEAR

SENSITIVE_DATA = {"Customer personal data", "Payment data"}
EVIDENCE_POINTS = {"pq_hybrid_default": 35, "pq_supported_not_preferred": 25}
ROADMAP_POINTS = {"Published": 15, "Shared privately": 10}
SUPPORT_POINTS = {"Yes": 10, "Planned": 5}
PRIORITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


@dataclass(frozen=True)
class VendorAction:
    priority: str
    title: str
    description: str


@dataclass(frozen=True)
class VendorAssessment:
    score: int
    status: str
    evidence_basis: str
    scan_pq_status: str
    required_by_year: int
    required_by_source: str
    deadline_gap_years: int | None
    contradictions: list[str]
    rationale: list[str]
    actions: list[VendorAction] = field(default_factory=list)


def scan_pq_status(vendor: Vendor) -> str:
    if vendor.scan_status != "completed" or not vendor.latest_scan:
        return "not scanned" if not vendor.scan_status else "scan failed"
    return (vendor.latest_scan.get("pq_key_exchange") or {}).get("status", "unknown")


def assess_vendor(vendor: Vendor, asset_deadlines: dict[int, tuple[str, int]]) -> VendorAssessment:
    """asset_deadlines maps asset id -> (asset name, Mosca complete-by year) for this organization."""
    linked = [(asset_deadlines[asset_id][0], asset_deadlines[asset_id][1]) for asset_id in vendor.supported_asset_ids or [] if asset_id in asset_deadlines]
    if linked:
        name, required_by = min(linked, key=lambda item: item[1])
        required_by_source = f"Mosca complete-by year of {name}"
    else:
        required_by, required_by_source = REGULATORY_TARGET_YEAR, "reported RBI Q-SAFE goal, used as a planning assumption; no linked assets"

    pq_status = scan_pq_status(vendor)
    evidenced = pq_status in {"pq_hybrid_default", "pq_supported_not_preferred", "classical_only"}
    sensitive = vendor.data_access in SENSITIVE_DATA
    rationale: list[str] = []
    contradictions: list[str] = []
    score = 0

    evidence_points = EVIDENCE_POINTS.get(pq_status, 0)
    score += evidence_points
    rationale.append(f"Endpoint scan: {pq_status} (+{evidence_points}).")

    roadmap_points = ROADMAP_POINTS.get(vendor.pq_roadmap, 0)
    score += roadmap_points
    rationale.append(f"PQ roadmap: {vendor.pq_roadmap} (+{roadmap_points}).")

    gap: int | None = None
    if pq_status == "pq_hybrid_default":
        # Verified evidence beats a stated plan: the key exchange is already post-quantum today.
        gap = 0
        score += 20
        rationale.append("Endpoint already negotiates post-quantum key exchange, so the key-exchange deadline is met (+20).")
    elif vendor.pq_target_year:
        gap = vendor.pq_target_year - required_by
        if gap <= 0:
            score += 20
            rationale.append(f"Target year {vendor.pq_target_year} meets the required {required_by} (+20).")
        else:
            rationale.append(f"Target year {vendor.pq_target_year} is {gap} year(s) after the required {required_by} (+0).")
    else:
        rationale.append("No PQ target year given (+0).")

    for label, value in (("Hybrid TLS", vendor.hybrid_tls_support), ("PQ signatures", vendor.pq_signature_support)):
        points = SUPPORT_POINTS.get(value, 0)
        score += points
        rationale.append(f"{label}: {value} (+{points}).")
    if vendor.cbom_provided:
        score += 5
    if vendor.crypto_agility_clause:
        score += 5
    rationale.append(f"CBOM provided: {'yes (+5)' if vendor.cbom_provided else 'no (+0)'}; crypto-agility clause: {'yes (+5)' if vendor.crypto_agility_clause else 'no (+0)'}.")

    if vendor.hybrid_tls_support == "Yes" and pq_status == "classical_only":
        contradictions.append("Vendor says hybrid TLS is supported, but the endpoint scan found classical-only key exchange.")
    if vendor.hybrid_tls_support == "No" and pq_status in {"pq_hybrid_default", "pq_supported_not_preferred"}:
        contradictions.append("Vendor says hybrid TLS is not supported, but the endpoint scan found ML-KEM key exchange.")

    blocking = (gap is not None and gap > 0) or (sensitive and vendor.pq_roadmap == "None" and pq_status != "pq_hybrid_default")
    if blocking:
        status = "Blocking"
    elif score >= 70 and not contradictions:
        status = "Ready"
    elif score >= 40:
        status = "On track"
    else:
        status = "At risk"

    if evidenced:
        evidence_basis = "Verified by scan" + (" + attested" if vendor.pq_roadmap != "Unknown" else "")
    else:
        evidence_basis = "Self-attested only" if vendor.pq_roadmap != "Unknown" or vendor.pq_target_year else "No evidence"

    return VendorAssessment(
        score=min(score, 100),
        status=status,
        evidence_basis=evidence_basis,
        scan_pq_status=pq_status,
        required_by_year=required_by,
        required_by_source=required_by_source,
        deadline_gap_years=gap,
        contradictions=contradictions,
        rationale=rationale,
        actions=vendor_actions(vendor, pq_status, required_by, gap, contradictions, sensitive),
    )


def vendor_actions(vendor: Vendor, pq_status: str, required_by: int, gap: int | None, contradictions: list[str], sensitive: bool) -> list[VendorAction]:
    current_year = datetime.now(UTC).year
    deadline = f"by {required_by}" if required_by >= current_year else f"now (the {required_by} deadline has already passed)"
    base = "Critical" if vendor.criticality == "Critical" and sensitive else "High" if sensitive or vendor.criticality in {"Critical", "High"} else "Medium"
    actions: list[VendorAction] = []
    if gap is not None and gap > 0:
        actions.append(VendorAction("Critical" if sensitive else "High", "Escalate late vendor PQ target",
                                    f"{vendor.name} targets {vendor.pq_target_year}, but dependent systems must complete migration {deadline}. Negotiate an earlier date, a compensating control, or plan an alternative supplier."))
    for contradiction in contradictions:
        actions.append(VendorAction(base, "Resolve attestation contradicted by scan", f"{contradiction} Ask {vendor.name} for configuration evidence."))
    if vendor.pq_roadmap in {"None", "Unknown"}:
        actions.append(VendorAction(base, "Request a post-quantum roadmap", f"Ask {vendor.name} for a written PQ migration roadmap with a target year and the algorithms planned (ML-KEM, ML-DSA)."))
    if pq_status == "classical_only":
        actions.append(VendorAction(base, "Ask vendor to enable hybrid key exchange", f"{vendor.service_endpoint or vendor.name} negotiates only classical key exchange. Request X25519MLKEM768 support on the service endpoint."))
    if pq_status in {"not scanned", "scan failed"} and vendor.service_endpoint:
        actions.append(VendorAction("Medium", "Scan the vendor endpoint", f"Run a scan of {vendor.service_endpoint} to verify the vendor's key-exchange claims."))
    if not vendor.cbom_provided:
        actions.append(VendorAction("Medium", "Request a CBOM", f"Ask {vendor.name} for a Cryptography Bill of Materials covering the services you consume."))
    if not vendor.crypto_agility_clause:
        when = f"at the {vendor.contract_renewal_year} renewal" if vendor.contract_renewal_year else "at the next contract change"
        actions.append(VendorAction("Medium", "Add PQ and crypto-agility contract clause", f"Add a clause {when} requiring {vendor.name} to support quantum-safe algorithms {deadline} and to replace algorithms on request."))
    return sorted(actions, key=lambda action: PRIORITY_ORDER[action.priority])
