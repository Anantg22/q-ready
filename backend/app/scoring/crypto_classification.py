from dataclasses import dataclass, field
from typing import Any

from app.models import Finding, ScanResult


MODERN_CLASSICAL_MARKERS = {
    "TLSV1.2": "TLSv1.2",
    "TLSV1.3": "TLSv1.3",
    "AES": "AES",
    "CHACHA20": "ChaCha20",
    "ECDHE": "ECDHE",
}
LEGACY_DEPRECATED_MARKERS = {
    "TLSV1.0": "TLSv1.0",
    "TLSV1.1": "TLSv1.1",
    "3DES": "3DES",
    "DES-CBC3": "3DES",
    "RC4": "RC4",
    "SHA-1": "SHA-1 signatures",
    "SHA1": "SHA-1 signatures",
    "WEAK DH": "weak DH",
}
CERTIFICATE_PUBLIC_KEY_MARKERS = {
    "RSA": "RSA",
    "RSAENCRYPTION": "RSA",
    "ECDSA": "ECDSA",
    "ID-ECPUBLICKEY": "ECDSA/ECDH",
    "EC PUBLIC KEY": "ECDSA/ECDH",
}

KEY_EXCHANGE_MARKERS = {
    "ECDHE": "ECDH/ECDHE",
    "ECDH": "ECDH/ECDHE",
    "X25519": "ECDH/ECDHE",
    "X448": "ECDH/ECDHE",
    "SECP": "ECDH/ECDHE",
    "PRIME256": "ECDH/ECDHE",
    "BRAINPOOL": "ECDH/ECDHE",
    "FFDHE": "finite-field DH",
    "DHE": "finite-field DH",
    " DH": "finite-field DH",
}
PQ_KEY_EXCHANGE_MARKERS = ("MLKEM", "ML-KEM", "KYBER")


@dataclass(frozen=True)
class CryptoClassification:
    modern_classical: list[str]
    legacy_deprecated: list[str]
    quantum_sensitive_public_key: list[str]
    evidence: list[str]
    summary: str
    post_quantum_key_exchange: list[str] = field(default_factory=list)
    pq_key_exchange_status: str = "unknown"

    @property
    def has_quantum_sensitive_public_key(self) -> bool:
        return bool(self.quantum_sensitive_public_key)

    @property
    def has_post_quantum_key_exchange(self) -> bool:
        return bool(self.post_quantum_key_exchange)

    @property
    def hndl_exposed(self) -> bool:
        """Harvest-now-decrypt-later depends on key establishment, not on certificate signatures.

        If ML-KEM/hybrid key exchange is negotiated by default, recorded traffic is protected even
        though the certificate is still RSA/ECDSA (authentication cannot be broken retroactively).
        Without positive PQ evidence we stay conservative and treat classical public-key use as exposed.
        """
        if self.has_post_quantum_key_exchange:
            return False
        return self.has_quantum_sensitive_public_key


def classify_crypto(latest_scan: ScanResult | None, findings: list[Finding]) -> CryptoClassification:
    observed: list[str] = []
    structured_quantum_evidence: list[str] = []
    post_quantum_evidence: list[str] = []
    pq_status = "unknown"
    if latest_scan and latest_scan.normalized_output:
        normalized = latest_scan.normalized_output
        observed.extend(normalized.get("observed_tls_versions") or [])
        observed.extend([
            normalized.get("negotiated_tls_version"),
            normalized.get("cipher_suite"),
            normalized.get("key_exchange"),
        ])
        certificate = normalized.get("certificate") or {}
        observed.extend([
            certificate.get("signature_algorithm"),
            certificate.get("public_key_algorithm"),
            str(certificate.get("public_key_size") or ""),
        ])
        observed.extend(normalized.get("deprecated_crypto") or [])

        certificate_algorithm = (certificate.get("public_key_algorithm") or "").upper()
        signature_algorithm = (certificate.get("signature_algorithm") or "").upper()
        pq_info = normalized.get("pq_key_exchange") or {}
        pq_status = pq_info.get("status") or "unknown"
        key_exchange_group = normalized.get("key_exchange_group") or ""
        key_exchange = " ".join(value for value in [normalized.get("key_exchange"), key_exchange_group] if value).upper()
        if pq_info.get("detail"):
            observed.append(pq_info["detail"])
        for marker, label in CERTIFICATE_PUBLIC_KEY_MARKERS.items():
            if marker in certificate_algorithm or marker in signature_algorithm:
                structured_quantum_evidence.append(label)
        if pq_status == "pq_hybrid_default" or any(marker in key_exchange for marker in PQ_KEY_EXCHANGE_MARKERS):
            # Hybrid groups such as X25519MLKEM768 contain a classical component, but the ML-KEM half
            # keeps the session key safe from a future quantum attacker, so it is not HNDL-exposed.
            post_quantum_evidence.append(pq_info.get("default_group") or key_exchange_group or normalized.get("key_exchange") or "ML-KEM hybrid")
        else:
            for marker, label in KEY_EXCHANGE_MARKERS.items():
                if marker in key_exchange and "STATIC KEY EXCHANGE INFERRED" not in key_exchange:
                    structured_quantum_evidence.append(label)
    for finding in findings:
        observed.extend([finding.title, finding.description, finding.evidence])

    evidence = [value for value in observed if value]
    normalized_observed = " | ".join(evidence).upper()
    modern = sorted({label for marker, label in MODERN_CLASSICAL_MARKERS.items() if marker in normalized_observed})
    legacy = sorted({label for marker, label in LEGACY_DEPRECATED_MARKERS.items() if marker in normalized_observed})
    quantum_sensitive = sorted(set(structured_quantum_evidence))
    post_quantum = sorted(set(post_quantum_evidence))

    if legacy:
        summary = "Legacy/deprecated cryptography observed alongside classical cryptographic material."
    elif post_quantum and quantum_sensitive:
        summary = f"Post-quantum hybrid key exchange ({', '.join(post_quantum)}) protects session keys; certificate authentication still uses quantum-sensitive public-key cryptography."
    elif post_quantum:
        summary = f"Post-quantum hybrid key exchange ({', '.join(post_quantum)}) observed."
    elif quantum_sensitive and pq_status == "pq_supported_not_preferred":
        summary = "Classical key exchange negotiated by default although the server supports post-quantum key exchange; quantum-sensitive public-key material observed."
    elif quantum_sensitive:
        summary = "Modern classical cryptography observed with quantum-sensitive public-key material."
    elif modern:
        summary = "Modern classical symmetric/TLS configuration observed."
    else:
        summary = "Insufficient cryptographic evidence observed for classification."

    return CryptoClassification(
        modern_classical=modern,
        legacy_deprecated=legacy,
        quantum_sensitive_public_key=quantum_sensitive,
        evidence=evidence,
        summary=summary,
        post_quantum_key_exchange=post_quantum,
        pq_key_exchange_status=pq_status,
    )