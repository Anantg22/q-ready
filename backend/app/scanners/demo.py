from app.scanners.base import BaseScanner, ScanResult, now_utc


class DemoScanner(BaseScanner):
    name = "demo"

    async def scan(self, target: str) -> ScanResult:
        started_at = now_utc()
        profile = self._profile_for_target(target)
        return ScanResult(
            scanner=self.name,
            target=target,
            scan_status="completed",
            started_at=started_at,
            completed_at=now_utc(),
            raw_output={"mode": "deterministic-demo", "target": target, "profile": profile},
            normalized_output=profile,
        )

    def _profile_for_target(self, target: str) -> dict:
        lowered = target.lower()
        if "pq" in lowered or "quantum-safe" in lowered:
            return {
                "target": target,
                "observed_tls_versions": ["TLSv1.3"],
                "negotiated_tls_version": "TLSv1.3",
                "cipher_suite": "TLS_AES_256_GCM_SHA384",
                "certificate": {
                    "subject": "CN=pq-demo.q-ready.local",
                    "issuer": "CN=Q-Ready Demo Modern CA",
                    "not_before": "Apr 01 00:00:00 2026 GMT",
                    "not_after": "Apr 01 00:00:00 2027 GMT",
                    "signature_algorithm": "ecdsa-with-SHA256",
                    "public_key_algorithm": "id-ecPublicKey",
                    "public_key_size": 256,
                },
                "key_exchange": "X25519MLKEM768",
                "key_exchange_group": "X25519MLKEM768",
                "pq_key_exchange": {
                    "status": "pq_hybrid_default",
                    "default_group": "X25519MLKEM768",
                    "default_group_class": "pq_hybrid",
                    "pq_probe_group": "X25519MLKEM768",
                    "pq_probe_supported": True,
                    "detail": "Post-quantum key exchange (X25519MLKEM768) is negotiated by default. Recorded traffic is protected against harvest-now-decrypt-later.",
                },
                "forward_secrecy": True,
                "deprecated_crypto": [],
            }
        if "legacy" in lowered or "old" in lowered:
            return {
                "target": target,
                "observed_tls_versions": ["TLSv1.0", "TLSv1.1", "TLSv1.2"],
                "negotiated_tls_version": "TLSv1.0",
                "cipher_suite": "DES-CBC3-SHA",
                "certificate": {
                    "subject": "CN=legacy-demo.q-ready.local",
                    "issuer": "CN=Q-Ready Demo Legacy CA",
                    "not_before": "Jan 01 00:00:00 2020 GMT",
                    "not_after": "Jan 01 00:00:00 2027 GMT",
                    "signature_algorithm": "sha1WithRSAEncryption",
                    "public_key_algorithm": "rsaEncryption",
                    "public_key_size": 1024,
                },
                "key_exchange": "RSA",
                "key_exchange_group": "RSA",
                "pq_key_exchange": {
                    "status": "classical_only",
                    "default_group": "RSA",
                    "default_group_class": "classical",
                    "pq_probe_group": None,
                    "pq_probe_supported": False,
                    "detail": "Static RSA key transport with no TLS 1.3 support; the server rejected all ML-KEM/hybrid groups. Recorded traffic is exposed to harvest-now-decrypt-later.",
                },
                "forward_secrecy": False,
                "deprecated_crypto": ["TLSv1.0", "TLSv1.1", "3DES", "SHA-1 certificate signature", "missing forward secrecy"],
            }
        if "mixed" in lowered or "partner" in lowered:
            return {
                "target": target,
                "observed_tls_versions": ["TLSv1.2", "TLSv1.3"],
                "negotiated_tls_version": "TLSv1.2",
                "cipher_suite": "ECDHE-RSA-AES256-GCM-SHA384",
                "certificate": {
                    "subject": "CN=partner-demo.q-ready.local",
                    "issuer": "CN=Q-Ready Demo Intermediate CA",
                    "not_before": "Mar 01 00:00:00 2024 GMT",
                    "not_after": "Mar 01 00:00:00 2027 GMT",
                    "signature_algorithm": "sha256WithRSAEncryption",
                    "public_key_algorithm": "rsaEncryption",
                    "public_key_size": 2048,
                },
                "key_exchange": "ECDHE-RSA",
                "key_exchange_group": "secp256r1",
                "pq_key_exchange": {
                    "status": "classical_only",
                    "default_group": "secp256r1",
                    "default_group_class": "classical",
                    "pq_probe_group": None,
                    "pq_probe_supported": False,
                    "detail": "Only classical key exchange (secp256r1) observed over TLS 1.2; the server rejected all ML-KEM/hybrid groups. Recorded traffic is exposed to harvest-now-decrypt-later.",
                },
                "forward_secrecy": True,
                "deprecated_crypto": [],
            }
        return {
            "target": target,
            "observed_tls_versions": ["TLSv1.2", "TLSv1.3"],
            "negotiated_tls_version": "TLSv1.3",
            "cipher_suite": "TLS_AES_256_GCM_SHA384",
            "certificate": {
                "subject": "CN=modern-demo.q-ready.local",
                "issuer": "CN=Q-Ready Demo Modern CA",
                "not_before": "Apr 01 00:00:00 2025 GMT",
                "not_after": "Apr 01 00:00:00 2028 GMT",
                "signature_algorithm": "ecdsa-with-SHA256",
                "public_key_algorithm": "id-ecPublicKey",
                "public_key_size": 256,
            },
            "key_exchange": "X25519, 253 bits",
            "key_exchange_group": "X25519",
            "pq_key_exchange": {
                "status": "classical_only",
                "default_group": "X25519",
                "default_group_class": "classical",
                "pq_probe_group": None,
                "pq_probe_supported": False,
                "detail": "Only classical key exchange (X25519) observed; the server rejected all ML-KEM/hybrid groups. Recorded traffic is exposed to harvest-now-decrypt-later.",
            },
            "forward_secrecy": True,
            "deprecated_crypto": [],
        }