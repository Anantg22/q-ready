from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class NormalizedFinding:
    category: str
    title: str
    description: str
    severity: str
    evidence: str
    recommendation: str
    quantum_relevance: str


def normalize_findings(normalized_output: dict[str, Any]) -> list[NormalizedFinding]:
    findings: list[NormalizedFinding] = []
    observed_versions = normalized_output.get("observed_tls_versions") or []
    cipher_suite = normalized_output.get("cipher_suite") or ""
    certificate = normalized_output.get("certificate") or {}
    forward_secrecy = normalized_output.get("forward_secrecy")
    deprecated_crypto = set(normalized_output.get("deprecated_crypto") or [])

    if "TLSv1.0" in observed_versions or "TLSv1.0" in deprecated_crypto:
        findings.append(NormalizedFinding(
            category="TLS Protocol",
            title="TLS 1.0 detected",
            description="The target accepted TLS 1.0 during passive protocol negotiation testing.",
            severity="High",
            evidence="Observed protocol: TLSv1.0",
            recommendation="Disable TLS 1.0 and require modern TLS versions.",
            quantum_relevance="Indirect",
        ))
    if "TLSv1.1" in observed_versions or "TLSv1.1" in deprecated_crypto:
        findings.append(NormalizedFinding(
            category="TLS Protocol",
            title="TLS 1.1 detected",
            description="The target accepted TLS 1.1 during passive protocol negotiation testing.",
            severity="Medium",
            evidence="Observed protocol: TLSv1.1",
            recommendation="Disable TLS 1.1 and require TLS 1.2 or TLS 1.3.",
            quantum_relevance="Indirect",
        ))

    cipher_upper = cipher_suite.upper()
    if "3DES" in deprecated_crypto or "DES-CBC3" in cipher_upper or "3DES" in cipher_upper:
        findings.append(NormalizedFinding(
            category="Cipher Suite",
            title="3DES cipher suite detected",
            description="The negotiated or accepted cipher suite uses 3DES, which is deprecated.",
            severity="High",
            evidence=f"Observed cipher suite: {cipher_suite}",
            recommendation="Disable 3DES cipher suites and prefer AEAD ciphers such as AES-GCM or ChaCha20-Poly1305.",
            quantum_relevance="Indirect",
        ))
    if "RC4" in deprecated_crypto or "RC4" in cipher_upper:
        findings.append(NormalizedFinding(
            category="Cipher Suite",
            title="RC4 cipher suite detected",
            description="The negotiated or accepted cipher suite uses RC4, which is deprecated.",
            severity="Critical",
            evidence=f"Observed cipher suite: {cipher_suite}",
            recommendation="Disable RC4 cipher suites immediately.",
            quantum_relevance="Indirect",
        ))

    signature_algorithm = certificate.get("signature_algorithm") or ""
    if "SHA-1 certificate signature" in deprecated_crypto or "sha1" in signature_algorithm.lower() or "sha-1" in signature_algorithm.lower():
        findings.append(NormalizedFinding(
            category="Certificate",
            title="SHA-1 certificate signature detected",
            description="The certificate chain includes a SHA-1 signature algorithm.",
            severity="High",
            evidence=f"Certificate signature algorithm: {signature_algorithm}",
            recommendation="Replace the certificate with one signed using SHA-256 or stronger.",
            quantum_relevance="Indirect",
        ))

    public_key_algorithm = certificate.get("public_key_algorithm") or ""
    public_key_size = certificate.get("public_key_size")
    if "weak RSA public key" in deprecated_crypto:
        findings.append(NormalizedFinding(
            category="Certificate",
            title="Weak RSA public key detected",
            description="The certificate public key is below current minimum expectations for RSA.",
            severity="High",
            evidence=f"Public key: {public_key_algorithm} {public_key_size} bits",
            recommendation="Use RSA 2048-bit or stronger, or an approved elliptic-curve certificate profile.",
            quantum_relevance="Direct",
        ))

    if "weak DH parameters" in deprecated_crypto:
        findings.append(NormalizedFinding(
            category="Key Exchange",
            title="Weak DH parameters detected",
            description="The observed ephemeral Diffie-Hellman parameters are below current strength expectations.",
            severity="High",
            evidence=f"Key exchange: {normalized_output.get('key_exchange')}",
            recommendation="Use ECDHE or DH parameters of at least 2048 bits.",
            quantum_relevance="Indirect",
        ))

    if forward_secrecy is False or "missing forward secrecy" in deprecated_crypto:
        findings.append(NormalizedFinding(
            category="Key Exchange",
            title="Missing forward secrecy",
            description="The observed key exchange does not provide forward secrecy.",
            severity="High",
            evidence=f"Forward secrecy observed: {forward_secrecy}",
            recommendation="Prefer TLS 1.3 or TLS 1.2 suites using ECDHE/DHE key exchange.",
            quantum_relevance="Direct",
        ))

    pq_info = normalized_output.get("pq_key_exchange") or {}
    pq_status = pq_info.get("status")
    if pq_status == "classical_only":
        findings.append(NormalizedFinding(
            category="Post-Quantum Readiness",
            title="Classical-only key exchange (HNDL exposure)",
            description="The server negotiated classical key exchange and rejected every ML-KEM/hybrid group offered. Traffic recorded today could be decrypted by a future quantum computer.",
            severity="Low",
            evidence=pq_info.get("detail") or f"Key exchange group: {normalized_output.get('key_exchange_group')}",
            recommendation="Enable the X25519MLKEM768 hybrid key-exchange group on the TLS 1.3 terminator, keeping X25519 as fallback.",
            quantum_relevance="Direct",
        ))
    elif pq_status == "pq_supported_not_preferred":
        findings.append(NormalizedFinding(
            category="Post-Quantum Readiness",
            title="Post-quantum key exchange supported but not preferred",
            description="The server accepts ML-KEM hybrid key exchange but chose a classical group for a client that offered both.",
            severity="Low",
            evidence=pq_info.get("detail") or "",
            recommendation="Prefer X25519MLKEM768 over classical groups in the server's group order.",
            quantum_relevance="Direct",
        ))

    return findings