import os

import pytest

from app.scanners import BaseScanner, DemoScanner, OpenSSLScanner
from app.scanners.openssl import find_openssl, detect_deprecated_crypto, parse_certificate_text, parse_handshake_output
from app.services.finding_normalizer import normalize_findings


@pytest.mark.anyio
async def test_scanner_interface() -> None:
    scanner = DemoScanner()
    assert isinstance(scanner, BaseScanner)
    result = await scanner.scan("modern-demo.example")
    assert result.scan_status == "completed"
    assert result.normalized_output["target"] == "modern-demo.example"


@pytest.mark.anyio
async def test_demo_scanner_legacy_profile() -> None:
    result = await DemoScanner().scan("legacy-demo.example")

    assert result.scanner == "demo"
    assert result.normalized_output["negotiated_tls_version"] == "TLSv1.0"
    assert "TLSv1.0" in result.normalized_output["deprecated_crypto"]
    assert result.normalized_output["forward_secrecy"] is False


def test_finding_normalization_tls_1_0_detection() -> None:
    findings = normalize_findings({
        "observed_tls_versions": ["TLSv1.0", "TLSv1.2"],
        "cipher_suite": "DES-CBC3-SHA",
        "certificate": {"signature_algorithm": "sha1WithRSAEncryption"},
        "forward_secrecy": False,
        "deprecated_crypto": [],
    })

    titles = {finding.title for finding in findings}
    assert "TLS 1.0 detected" in titles
    assert any(finding.evidence == "Observed protocol: TLSv1.0" for finding in findings)


def test_modern_tls_has_no_findings() -> None:
    findings = normalize_findings({
        "observed_tls_versions": ["TLSv1.2", "TLSv1.3"],
        "cipher_suite": "TLS_AES_256_GCM_SHA384",
        "certificate": {"signature_algorithm": "ecdsa-with-SHA256", "public_key_algorithm": "id-ecPublicKey", "public_key_size": 256},
        "forward_secrecy": True,
        "deprecated_crypto": [],
    })

    assert findings == []


def test_certificate_parsing() -> None:
    parsed = parse_certificate_text("""
subject=CN=example.com
issuer=CN=Example Issuer
notBefore=Jan 01 00:00:00 2024 GMT
notAfter=Jan 01 00:00:00 2027 GMT
        Signature Algorithm: sha256WithRSAEncryption
            Public Key Algorithm: rsaEncryption
                Public-Key: (2048 bit)
SHA256 Fingerprint=AA:BB:CC
""")

    assert parsed["subject"] == "CN=example.com"
    assert parsed["issuer"] == "CN=Example Issuer"
    assert parsed["signature_algorithm"] == "sha256WithRSAEncryption"
    assert parsed["public_key_algorithm"] == "rsaEncryption"
    assert parsed["public_key_size"] == 2048
    assert parsed["sha256_fingerprint"] == "AA:BB:CC"


@pytest.mark.anyio
async def test_openssl_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scanners.openssl.find_openssl", lambda: None)

    result = await OpenSSLScanner().scan("example.com")

    assert result.scan_status == "failed"
    assert "OpenSSL was not found" in result.error_message
    assert "do not fall back to demo data" in result.error_message
    assert result.normalized_output == {}


@pytest.mark.anyio
async def test_failed_target_does_not_fabricate_findings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scanners.openssl.shutil.which", lambda _: "openssl")

    async def fake_run_openssl(args: list[str], input_text: str | None = None) -> tuple[int, str]:
        return 1, "connect:errno=110"

    monkeypatch.setattr("app.scanners.openssl.run_openssl", fake_run_openssl)

    result = await OpenSSLScanner().scan("unreachable.example")

    assert result.scan_status == "failed"
    assert result.error_message == "Target was unreachable or TLS handshake failed. Live scans do not fall back to demo data."
    assert result.normalized_output == {}
    assert normalize_findings(result.normalized_output) == []


def test_weak_dh_parameter_detection() -> None:
    findings = normalize_findings({
        "observed_tls_versions": ["TLSv1.2"],
        "cipher_suite": "DHE-RSA-AES256-SHA",
        "certificate": {"signature_algorithm": "sha256WithRSAEncryption"},
        "key_exchange": "DH, 1024 bits",
        "forward_secrecy": True,
        "deprecated_crypto": ["weak DH parameters"],
    })

    assert any(finding.title == "Weak DH parameters detected" for finding in findings)
    assert any(finding.evidence == "Key exchange: DH, 1024 bits" for finding in findings)



def test_parse_brief_openssl_cipher_and_protocol() -> None:
    parsed = parse_handshake_output("""
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: CN = cloudflare.example
""")

    assert parsed["protocol"] == "TLSv1.3"
    assert parsed["cipher_suite"] == "TLS_AES_256_GCM_SHA384"


def test_parse_legacy_openssl_cipher_line() -> None:
    parsed = parse_handshake_output("""
New, TLSv1.0, Cipher is DES-CBC3-SHA
    Protocol  : TLSv1
    Cipher    : DES-CBC3-SHA
""")

    assert parsed["protocol"] == "TLSv1"
    assert parsed["cipher_suite"] == "DES-CBC3-SHA"


def test_deprecated_crypto_detects_3des_and_weak_dh() -> None:
    deprecated = detect_deprecated_crypto(
        observed_versions=["TLSv1.2"],
        cipher_suite="DES-CBC3-SHA",
        certificate={"signature_algorithm": "sha256WithRSAEncryption"},
        forward_secrecy=True,
        key_exchange="DH, 1024 bits",
    )

    assert "3DES" in deprecated
    assert "weak DH parameters" in deprecated


@pytest.mark.anyio
async def test_openssl_live_scan_preserves_certificate_evidence_and_never_uses_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scanners.openssl.shutil.which", lambda _: "openssl")

    cert_pem = "-----BEGIN CERTIFICATE-----\nMIIDdemo\n-----END CERTIFICATE-----"

    async def fake_run_openssl(args: list[str], input_text: str | None = None) -> tuple[int, str]:
        joined = " ".join(args)
        if args[0] == "x509":
            return 0, """
subject=CN=cloudflare.example
issuer=CN=Example CA
notBefore=Jan 01 00:00:00 2025 GMT
notAfter=Jan 01 00:00:00 2026 GMT
        Signature Algorithm: ecdsa-with-SHA256
            Public Key Algorithm: id-ecPublicKey
                Public-Key: (256 bit)
SHA256 Fingerprint=11:22:33
"""
        if "-tls1_3" in joined:
            return 0, "Protocol version: TLSv1.3\nCiphersuite: TLS_AES_256_GCM_SHA384\n"
        if "-tls1_2" in joined:
            return 0, "Protocol version: TLSv1.2\nCiphersuite: ECDHE-ECDSA-AES128-GCM-SHA256\n"
        if "-showcerts" in joined:
            return 0, f"Protocol version: TLSv1.3\nCiphersuite: TLS_AES_256_GCM_SHA384\n{cert_pem}\n"
        return 1, "handshake failure"

    monkeypatch.setattr("app.scanners.openssl.run_openssl", fake_run_openssl)

    result = await OpenSSLScanner().scan("cloudflare.example")

    assert result.scanner == "openssl"
    assert result.scan_status == "completed"
    assert result.normalized_output["negotiated_tls_version"] == "TLSv1.3"
    assert result.normalized_output["cipher_suite"] == "TLS_AES_256_GCM_SHA384"
    assert result.normalized_output["certificate"]["pem"] == cert_pem
    assert result.normalized_output["certificate"]["sha256_fingerprint"] == "11:22:33"
    assert result.normalized_output["deprecated_crypto"] == []


# --- Post-quantum key exchange detection -------------------------------------------------

from app.scanners.openssl import assess_pq_key_exchange, classify_group, parse_key_exchange, parse_negotiated_group  # noqa: E402

CLOUDFLARE_BRIEF = """CONNECTION ESTABLISHED
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_256_GCM_SHA384
Peer certificate: CN=cloudflare.com
Signature type: ecdsa_secp256r1_sha256
Negotiated TLS1.3 group: X25519MLKEM768
DONE
"""
GITHUB_BRIEF = """CONNECTION ESTABLISHED
Protocol version: TLSv1.3
Ciphersuite: TLS_AES_128_GCM_SHA256
Peer Temp Key: X25519, 253 bits
DONE
"""
PQ_REJECTED = "error:0A000410:SSL routines:ssl3_read_bytes:tls alert handshake failure:SSL alert number 40"


def test_parse_negotiated_group_reads_pq_and_classical_formats() -> None:
    assert parse_negotiated_group(CLOUDFLARE_BRIEF) == "X25519MLKEM768"
    assert parse_negotiated_group(GITHUB_BRIEF) == "X25519"
    assert parse_negotiated_group("Server Temp Key: ECDH, P-256, 256 bits") == "ECDH"
    assert parse_key_exchange(CLOUDFLARE_BRIEF, "TLS_AES_256_GCM_SHA384") == "X25519MLKEM768"
    assert parse_key_exchange(GITHUB_BRIEF, "TLS_AES_128_GCM_SHA256") == "X25519, 253 bits"


def test_classify_group() -> None:
    assert classify_group("X25519MLKEM768") == "pq_hybrid"
    assert classify_group("SecP256r1MLKEM768") == "pq_hybrid"
    assert classify_group("MLKEM1024") == "pq_pure"
    assert classify_group("X25519") == "classical"
    assert classify_group("secp384r1") == "classical"
    assert classify_group(None) is None


def test_pq_status_default_supported_classical_unknown() -> None:
    assert assess_pq_key_exchange("X25519MLKEM768", 0, CLOUDFLARE_BRIEF)["status"] == "pq_hybrid_default"
    assert assess_pq_key_exchange("X25519", 0, CLOUDFLARE_BRIEF)["status"] == "pq_supported_not_preferred"
    classical = assess_pq_key_exchange("X25519", 1, PQ_REJECTED)
    assert classical["status"] == "classical_only"
    assert classical["pq_probe_supported"] is False
    unknown = assess_pq_key_exchange("X25519", 1, "Call to SSL_CONF_cmd(-groups, X25519MLKEM768) failed")
    assert unknown["status"] == "unknown"
    assert unknown["pq_probe_supported"] is None
    assert assess_pq_key_exchange("X25519", 124, "OpenSSL command timed out.")["status"] == "unknown"


def _fake_openssl(default_output: str, pq_probe: tuple[int, str]):
    async def fake_run_openssl(args: list[str], input_text: str | None = None) -> tuple[int, str]:
        joined = " ".join(args)
        if args[0] == "x509":
            return 0, "Public Key Algorithm: id-ecPublicKey\nSignature Algorithm: ecdsa-with-SHA256\nPublic-Key: (256 bit)\n"
        if "-groups" in joined:
            return pq_probe
        if "-tls1_3" in joined or "-showcerts" in joined:
            return 0, default_output + "\n-----BEGIN CERTIFICATE-----\nMIIDdemo\n-----END CERTIFICATE-----\n"
        return 1, "handshake failure"
    return fake_run_openssl


@pytest.mark.anyio
async def test_live_scan_detects_hybrid_pq_key_exchange(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scanners.openssl.shutil.which", lambda _: "openssl")
    monkeypatch.setattr("app.scanners.openssl.run_openssl", _fake_openssl(CLOUDFLARE_BRIEF, (0, CLOUDFLARE_BRIEF)))

    result = await OpenSSLScanner().scan("cloudflare.example")
    normalized = result.normalized_output

    assert normalized["key_exchange"] == "X25519MLKEM768"
    assert normalized["key_exchange_group"] == "X25519MLKEM768"
    assert normalized["pq_key_exchange"]["status"] == "pq_hybrid_default"
    assert not any(f.category == "Post-Quantum Readiness" for f in normalize_findings(normalized))


@pytest.mark.anyio
async def test_live_scan_flags_classical_only_key_exchange(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scanners.openssl.shutil.which", lambda _: "openssl")
    monkeypatch.setattr("app.scanners.openssl.run_openssl", _fake_openssl(GITHUB_BRIEF, (1, PQ_REJECTED)))

    result = await OpenSSLScanner().scan("github.example")
    normalized = result.normalized_output

    assert normalized["key_exchange_group"] == "X25519"
    assert normalized["pq_key_exchange"]["status"] == "classical_only"
    findings = normalize_findings(normalized)
    assert any(f.title == "Classical-only key exchange (HNDL exposure)" and f.quantum_relevance == "Direct" for f in findings)


@pytest.mark.skipif(os.name != "nt", reason="Windows install folders")
def test_find_openssl_in_git_for_windows_when_not_on_path(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    program = tmp_path / "Git" / "usr" / "bin" / "openssl.exe"
    program.parent.mkdir(parents=True)
    program.write_bytes(b"")
    monkeypatch.setenv("PATH", "")
    for name in ("ProgramW6432", "ProgramFiles", "LOCALAPPDATA"):
        monkeypatch.setenv(name, str(tmp_path))
    monkeypatch.setattr("app.scanners.openssl.shutil.which", lambda _: None)

    assert find_openssl() == str(program)
    program.unlink()
    assert find_openssl() is None

