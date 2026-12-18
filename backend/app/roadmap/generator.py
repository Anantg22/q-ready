from dataclasses import dataclass

from app.models import Asset, Finding
from app.scoring.risk_engine import RiskAssessment

TIMEFRAME_ORDER = {"Immediate": 0, "Short Term": 1, "Medium Term": 2, "Long Term": 3}
PRIORITY_ORDER = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}


@dataclass(frozen=True)
class RoadmapAction:
    asset_id: int
    asset: str
    priority: str
    timeframe: str
    title: str
    description: str
    rationale: str
    impact: str
    effort: str
    status: str = "Not Started"


def generate_roadmap_items(asset: Asset, findings: list[Finding], assessment: RiskAssessment) -> list[RoadmapAction]:
    actions: list[RoadmapAction] = []
    finding_text = " | ".join([f"{finding.title}: {finding.evidence}" for finding in findings])
    titles = {finding.title for finding in findings}
    legacy = assessment.crypto_classification.legacy_deprecated
    quantum_sensitive = assessment.crypto_classification.quantum_sensitive_public_key
    hndl_level = assessment.hndl.level
    pq_key_exchange = assessment.crypto_classification.post_quantum_key_exchange
    pq_status = assessment.crypto_classification.pq_key_exchange_status
    asset_label = asset.asset_name or asset.hostname

    def add(priority: str, timeframe: str, title: str, description: str, rationale: str, impact: str, effort: str) -> None:
        key = (timeframe, title, asset.id)
        if any((item.timeframe, item.title, item.asset_id) == key for item in actions):
            return
        actions.append(RoadmapAction(asset.id, asset_label, priority, timeframe, title, description, rationale, impact, effort))

    if "TLS 1.0 detected" in titles or "TLS 1.1 detected" in titles:
        add("High", "Immediate", "Disable deprecated TLS versions", "Disable TLS 1.0 and TLS 1.1 on the public endpoint and require modern TLS versions.", finding_text, "High", "Medium")
    if "3DES cipher suite detected" in titles or "RC4 cipher suite detected" in titles:
        add("High", "Immediate", "Remove weak or deprecated cipher suites", "Remove deprecated cipher suites such as 3DES or RC4 from the allowed TLS configuration.", finding_text, "High", "Medium")
    if "SHA-1 certificate signature detected" in titles:
        add("High", "Immediate", "Review legacy certificate signature algorithms", "Replace certificates using SHA-1 signatures with certificates signed using modern algorithms.", finding_text, "High", "Low")
    if "Weak DH parameters detected" in titles or "Missing forward secrecy" in titles:
        add("High", "Immediate", "Strengthen key exchange configuration", "Prioritize ECDHE or TLS 1.3 suites and remove weak finite-field DH parameters where observed.", finding_text, "High", "Medium")

    if asset.confidentiality_horizon == "5+ years" or hndl_level in {"High", "Critical"}:
        add("High", "Immediate", "Identify systems containing long-lived sensitive data", "Confirm whether this asset handles data with multi-year confidentiality needs and document retention expectations.", assessment.hndl.rationale, "High", "Low")

    if pq_status == "classical_only":
        add("High", "Short Term", "Enable hybrid post-quantum key exchange", "Enable the X25519MLKEM768 hybrid group (ML-KEM-768 + X25519) on this endpoint's TLS 1.3 terminator (OpenSSL 3.5+, BoringSSL, or CDN/load-balancer setting), keeping X25519 as fallback.", "The scanner observed only classical key exchange; the server rejected all ML-KEM/hybrid groups, so recorded traffic is exposed to harvest-now-decrypt-later.", "High", "Medium")
    elif pq_status == "pq_supported_not_preferred":
        add("High", "Immediate", "Prefer hybrid post-quantum key exchange", "Reorder the server's supported groups so X25519MLKEM768 is preferred over classical groups for clients that offer it.", "The server accepts ML-KEM hybrid key exchange but negotiated a classical group by default.", "High", "Low")
    elif pq_key_exchange:
        add("Medium", "Short Term", "Enforce hybrid key exchange on all client paths", "Confirm partner, mobile, and API clients also negotiate ML-KEM hybrid groups, and monitor the share of classical-only handshakes.", f"Post-quantum key exchange observed by default: {', '.join(pq_key_exchange)}.", "Medium", "Low")
        add("Medium", "Medium Term", "Plan post-quantum certificates (ML-DSA)", "Track CA and client support for ML-DSA or composite certificates; key exchange is already PQ-protected, so authentication is the remaining migration.", "Certificate signatures remain classical RSA/ECDSA.", "Medium", "Medium")

    add("Medium", "Short Term", "Establish cryptographic inventory entry", "Document TLS versions, certificate algorithms, public-key dependencies, ownership, and renewal path for this asset.", assessment.crypto_classification.summary, "Medium", "Low")

    if quantum_sensitive:
        add("Medium", "Short Term", "Identify RSA and ECC dependencies", "Record quantum-sensitive public-key dependencies and their business process dependencies.", "; ".join(assessment.crypto_classification.evidence), "Medium", "Medium")
        add("Medium", "Short Term", "Map cryptography to business processes", "Map this asset's cryptographic dependencies to payments, customer access, partner integrations, or other affected processes.", f"Observed quantum-sensitive public-key material: {', '.join(quantum_sensitive)}", "Medium", "Medium")

    if asset.crypto_agility_readiness in {"Low", "Unknown"} or assessment.risk_label in {"High", "Critical"}:
        add("High", "Short Term", "Define crypto-agility requirements", "Define ownership, configuration management, and change windows needed to replace cryptographic primitives without major redesign.", assessment.rationale, "High", "Medium")
        add("High", "Short Term", "Assign owner to high-risk asset", "Assign technical and business owners for remediation decisions, testing, and acceptance of residual risk.", f"Asset risk label: {assessment.risk_label}; HNDL level: {hndl_level}.", "High", "Low")

    if quantum_sensitive or asset.confidentiality_horizon == "5+ years":
        if not pq_key_exchange:
            add("Medium", "Medium Term", "Pilot post-quantum cryptography", "Evaluate PQC or hybrid approaches in a controlled pilot before production migration.", assessment.hndl.rationale, "Medium", "High")
        if not pq_key_exchange:
            add("Medium", "Medium Term", "Evaluate hybrid key-establishment approaches", "Assess hybrid key establishment options for services where the PQ capability of clients or intermediaries is unknown.", f"Quantum-sensitive public-key material observed: {', '.join(quantum_sensitive) or 'not observed'}.", "Medium", "High")
        add("Medium", "Medium Term", "Update certificate and key-management architecture", "Review certificate issuance, rotation, and key-management workflows for future PQC and hybrid certificate support.", assessment.crypto_classification.summary, "Medium", "High")
        add("Medium", "Medium Term", "Assess vendor PQC roadmaps", "Request PQC readiness timelines from providers connected to this asset or supporting its certificate/key-management stack.", "Migration depends on vendor and ecosystem readiness for public-facing services.", "Medium", "Medium")

    if asset.confidentiality_horizon == "5+ years":
        add("High", "Medium Term", "Prioritize systems with 5+ year confidentiality", "Place this asset in the early migration candidate list because confidentiality requirements extend beyond five years.", f"Confidentiality horizon: {asset.confidentiality_horizon}.", "High", "Medium")

    add("Medium", "Long Term", "Execute PQC migration when ecosystem-ready", "Migrate approved services to validated PQC or hybrid configurations after testing and governance approval.", "Long-term action follows pilot validation and standards/vendor readiness.", "High", "High")
    add("Medium", "Long Term", "Validate interoperability", "Validate clients, partners, monitoring, and certificate lifecycle workflows after migration changes.", "Financial services endpoints depend on broad client and partner interoperability.", "High", "Medium")
    if legacy:
        add("High", "Long Term", "Retire obsolete cryptographic dependencies", "Remove legacy cryptographic dependencies from configurations, templates, runbooks, and vendor requirements.", f"Legacy/deprecated items observed: {', '.join(legacy)}.", "High", "Medium")
    add("Low", "Long Term", "Continuously reassess cryptographic posture", "Re-run passive cryptographic scans and update roadmap priorities as standards, vendors, and exposure change.", "Quantum readiness is an ongoing governance and technology-risk process.", "Medium", "Low")

    return sorted(actions, key=lambda item: (TIMEFRAME_ORDER[item.timeframe], PRIORITY_ORDER[item.priority], item.asset, item.title))
