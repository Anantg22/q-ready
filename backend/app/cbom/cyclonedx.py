"""Cryptography Bill of Materials (CBOM) export in CycloneDX 1.6 format.

Each assessed asset becomes an application component that depends on the cryptographic assets observed
in its latest scan: the TLS protocol, the key-exchange group, the certificate, and the algorithms behind
them. Algorithms are shared across assets so the inventory shows, for example, how many endpoints still
rely on a quantum-vulnerable key exchange.

nistQuantumSecurityLevel follows CycloneDX usage: 0 means not quantum-safe (RSA, ECDSA, ECDH/X25519),
and levels 1-5 correspond to the NIST post-quantum security categories.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from typing import Any

from app.models import Asset, Organization, ScanResult
from app.scoring.risk_engine import RiskAssessment

CBOM_SPEC_VERSION = "1.6"

# name -> (primitive, classical security bits, NIST quantum security level, OID or None)
ALGORITHMS: dict[str, tuple[str, int, int, str | None]] = {
    "X25519MLKEM768": ("kem", 128, 3, None),
    "SecP256r1MLKEM768": ("kem", 128, 3, None),
    "SecP384r1MLKEM1024": ("kem", 192, 5, None),
    "ML-KEM-512": ("kem", 128, 1, "2.16.840.1.101.3.4.4.1"),
    "ML-KEM-768": ("kem", 192, 3, "2.16.840.1.101.3.4.4.2"),
    "ML-KEM-1024": ("kem", 256, 5, "2.16.840.1.101.3.4.4.3"),
    "X25519": ("key-agree", 128, 0, "1.3.101.110"),
    "X448": ("key-agree", 224, 0, "1.3.101.111"),
    "ECDH P-256": ("key-agree", 128, 0, None),
    "ECDH P-384": ("key-agree", 192, 0, None),
    "ECDH": ("key-agree", 128, 0, None),
    "DH": ("key-agree", 112, 0, None),
    "RSA key transport": ("pke", 112, 0, None),
    "ECDSA P-256": ("signature", 128, 0, "1.2.840.10045.4.3.2"),
    "ECDSA P-384": ("signature", 192, 0, "1.2.840.10045.4.3.3"),
    "ECDSA": ("signature", 128, 0, None),
    "RSA-1024": ("signature", 80, 0, "1.2.840.113549.1.1.1"),
    "RSA-2048": ("signature", 112, 0, "1.2.840.113549.1.1.1"),
    "RSA-3072": ("signature", 128, 0, "1.2.840.113549.1.1.1"),
    "RSA-4096": ("signature", 152, 0, "1.2.840.113549.1.1.1"),
    "RSA": ("signature", 112, 0, "1.2.840.113549.1.1.1"),
    "AES-128-GCM": ("ae", 128, 1, "2.16.840.1.101.3.4.1.6"),
    "AES-256-GCM": ("ae", 256, 5, "2.16.840.1.101.3.4.1.46"),
    "ChaCha20-Poly1305": ("ae", 256, 5, None),
    "3DES": ("block-cipher", 112, 0, None),
    "RC4": ("stream-cipher", 0, 0, None),
    "SHA-1": ("hash", 63, 0, "1.3.14.3.2.26"),
    "SHA-256": ("hash", 128, 2, "2.16.840.1.101.3.4.2.1"),
    "SHA-384": ("hash", 192, 4, "2.16.840.1.101.3.4.2.2"),
}


def _ref(kind: str, name: str) -> str:
    return f"crypto/{kind}/{re.sub(r'[^A-Za-z0-9.-]+', '-', name).strip('-').lower()}"


def key_exchange_algorithm(normalized: dict[str, Any]) -> str | None:
    group = normalized.get("key_exchange_group") or ""
    key_exchange = normalized.get("key_exchange") or ""
    text = f"{group} {key_exchange}".upper()
    for name in ("X25519MLKEM768", "SECP256R1MLKEM768", "SECP384R1MLKEM1024"):
        if name in text:
            return {"X25519MLKEM768": "X25519MLKEM768", "SECP256R1MLKEM768": "SecP256r1MLKEM768", "SECP384R1MLKEM1024": "SecP384r1MLKEM1024"}[name]
    for size in ("1024", "768", "512"):
        if f"MLKEM{size}" in text:
            return f"ML-KEM-{size}"
    if "X25519" in text:
        return "X25519"
    if "X448" in text:
        return "X448"
    if "384" in text and ("SECP" in text or "ECDH" in text):
        return "ECDH P-384"
    if "SECP256" in text or "PRIME256" in text or "P-256" in text:
        return "ECDH P-256"
    if "ECDH" in text:
        return "ECDH"
    if "DH" in text:
        return "DH"
    if "RSA" in text:
        return "RSA key transport"
    if normalized.get("negotiated_tls_version") == "TLSv1.3":
        # TLS 1.3 always uses ephemeral (EC)DH or a KEM; the group was not captured by this scan.
        return "ECDH"
    return None


def certificate_key_algorithm(certificate: dict[str, Any]) -> str | None:
    algorithm = (certificate.get("public_key_algorithm") or "").lower()
    size = certificate.get("public_key_size")
    if "rsa" in algorithm:
        return f"RSA-{size}" if size in {1024, 2048, 3072, 4096} else "RSA"
    if "ec" in algorithm:
        return {256: "ECDSA P-256", 384: "ECDSA P-384"}.get(size, "ECDSA")
    return None


def cipher_suite_algorithms(cipher_suite: str | None) -> list[str]:
    upper = (cipher_suite or "").upper()
    found = []
    if "AES_256_GCM" in upper or "AES256-GCM" in upper:
        found.append("AES-256-GCM")
    if "AES_128_GCM" in upper or "AES128-GCM" in upper:
        found.append("AES-128-GCM")
    if "CHACHA20" in upper:
        found.append("ChaCha20-Poly1305")
    if "3DES" in upper or "DES-CBC3" in upper:
        found.append("3DES")
    if "RC4" in upper:
        found.append("RC4")
    if upper.endswith("SHA384"):
        found.append("SHA-384")
    elif upper.endswith("SHA256"):
        found.append("SHA-256")
    elif upper.endswith("SHA"):
        found.append("SHA-1")
    return found


def _algorithm_component(name: str) -> dict[str, Any]:
    primitive, classical, quantum, oid = ALGORITHMS.get(name, ("unknown", 0, 0, None))
    component: dict[str, Any] = {
        "type": "cryptographic-asset",
        "bom-ref": _ref("algorithm", name),
        "name": name,
        "cryptoProperties": {
            "assetType": "algorithm",
            "algorithmProperties": {
                "primitive": primitive,
                "executionEnvironment": "software-plain-ram",
                "implementationPlatform": "unknown",
                "classicalSecurityLevel": classical,
                "nistQuantumSecurityLevel": quantum,
            },
        },
        "properties": [{"name": "q-ready:quantum_safe", "value": str(quantum > 0).lower()}],
    }
    if oid:
        component["cryptoProperties"]["oid"] = oid
    return component


def build_cbom(organization: Organization, entries: list[tuple[Asset, ScanResult | None, RiskAssessment]], vendors: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    components: dict[str, dict[str, Any]] = {}
    dependencies: list[dict[str, Any]] = []
    usage: dict[str, int] = {}

    def add(component: dict[str, Any]) -> str:
        components.setdefault(component["bom-ref"], component)
        return component["bom-ref"]

    def add_algorithm(name: str) -> str:
        usage[name] = usage.get(name, 0) + 1
        return add(_algorithm_component(name))

    for asset, scan, assessment in entries:
        app_ref = f"asset/{asset.id}"
        depends_on: list[str] = []
        normalized = (scan.normalized_output if scan and scan.scan_status == "completed" else None) or {}

        if normalized:
            kex = key_exchange_algorithm(normalized)
            kex_ref = add_algorithm(kex) if kex else None
            if kex_ref:
                depends_on.append(kex_ref)

            suite_refs = [add_algorithm(name) for name in cipher_suite_algorithms(normalized.get("cipher_suite"))]
            depends_on.extend(suite_refs)

            certificate = normalized.get("certificate") or {}
            cert_algorithm = certificate_key_algorithm(certificate)
            cert_alg_ref = add_algorithm(cert_algorithm) if cert_algorithm else None
            if certificate.get("subject"):
                cert_ref = add({
                    "type": "cryptographic-asset",
                    "bom-ref": f"crypto/certificate/{asset.id}",
                    "name": certificate.get("subject"),
                    "cryptoProperties": {
                        "assetType": "certificate",
                        "certificateProperties": {
                            "subjectName": certificate.get("subject"),
                            "issuerName": certificate.get("issuer"),
                            "notValidBefore": certificate.get("not_before"),
                            "notValidAfter": certificate.get("not_after"),
                            "certificateFormat": "X.509",
                            **({"signatureAlgorithmRef": cert_alg_ref, "subjectPublicKeyRef": cert_alg_ref} if cert_alg_ref else {}),
                        },
                    },
                    "properties": [{"name": "q-ready:signature_algorithm", "value": certificate.get("signature_algorithm") or "unknown"}],
                })
                depends_on.append(cert_ref)
            elif cert_alg_ref:
                depends_on.append(cert_alg_ref)

            version = (normalized.get("negotiated_tls_version") or "").replace("TLSv", "")
            if version:
                protocol_ref = add({
                    "type": "cryptographic-asset",
                    "bom-ref": f"crypto/protocol/tls/{asset.id}",
                    "name": f"TLS {version} ({asset.hostname})",
                    "cryptoProperties": {
                        "assetType": "protocol",
                        "protocolProperties": {
                            "type": "tls",
                            "version": version,
                            "cipherSuites": [{"name": normalized.get("cipher_suite") or "unknown", "algorithms": suite_refs + ([kex_ref] if kex_ref else [])}],
                        },
                    },
                })
                depends_on.append(protocol_ref)

        pq_status = (normalized.get("pq_key_exchange") or {}).get("status", "not scanned")
        components[app_ref] = {
            "type": "application",
            "bom-ref": app_ref,
            "name": asset.asset_name,
            "description": f"{asset.asset_type} at {asset.url}",
            "properties": [
                {"name": "q-ready:hostname", "value": asset.hostname},
                {"name": "q-ready:pq_key_exchange_status", "value": pq_status},
                {"name": "q-ready:hndl_level", "value": assessment.hndl.level},
                {"name": "q-ready:risk_label", "value": assessment.risk_label},
                {"name": "q-ready:mosca_status", "value": assessment.mosca.status},
                {"name": "q-ready:migration_start_by", "value": str(assessment.mosca.start_by_year)},
                {"name": "q-ready:data_sensitivity", "value": asset.data_sensitivity},
                {"name": "q-ready:confidentiality_horizon", "value": asset.confidentiality_horizon},
            ],
        }
        dependencies.append({"ref": app_ref, "dependsOn": sorted(set(depends_on))})

    services = []
    for vendor in vendors or []:
        assessment = vendor["assessment"]
        service_ref = f"vendor/{vendor['id']}"
        service: dict[str, Any] = {
            "bom-ref": service_ref,
            "provider": {"name": vendor["name"]},
            "name": f"{vendor['name']} ({vendor['category']})",
            "properties": [
                {"name": "q-ready:vendor_status", "value": assessment["status"]},
                {"name": "q-ready:vendor_score", "value": str(assessment["score"])},
                {"name": "q-ready:evidence_basis", "value": assessment["evidence_basis"]},
                {"name": "q-ready:pq_key_exchange_status", "value": assessment["scan_pq_status"]},
                {"name": "q-ready:required_by_year", "value": str(assessment["required_by_year"])},
                {"name": "q-ready:vendor_pq_target_year", "value": str(vendor.get("pq_target_year") or "unknown")},
                {"name": "q-ready:data_access", "value": vendor["data_access"]},
            ],
        }
        if vendor.get("service_endpoint"):
            service["endpoints"] = [f"https://{vendor['service_endpoint']}"]
        services.append(service)
        for asset_id in vendor.get("supported_asset_ids") or []:
            for dependency in dependencies:
                if dependency["ref"] == f"asset/{asset_id}":
                    dependency["dependsOn"] = sorted(set(dependency["dependsOn"]) | {service_ref})

    quantum_vulnerable = sorted(name for name in usage if ALGORITHMS.get(name, ("", 0, 0, None))[2] == 0 and ALGORITHMS.get(name, ("unknown",))[0] in {"key-agree", "pke", "signature"})
    return {
        "bomFormat": "CycloneDX",
        "specVersion": CBOM_SPEC_VERSION,
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": {"components": [{"type": "application", "name": "Q-Ready", "version": "2.0.0"}]},
            "component": {"type": "application", "bom-ref": f"organization/{organization.id}", "name": organization.name},
            "properties": [
                {"name": "q-ready:asset_count", "value": str(len(entries))},
                {"name": "q-ready:quantum_vulnerable_public_key_algorithms", "value": ", ".join(quantum_vulnerable) or "none"},
                {"name": "q-ready:algorithm_usage", "value": ", ".join(f"{name}={count}" for name, count in sorted(usage.items()))},
            ],
        },
        "components": list(components.values()),
        **({"services": services} if services else {}),
        "dependencies": dependencies,
    }
