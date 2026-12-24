import asyncio
import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from app.config import get_settings
from app.scanners.base import BaseScanner, ScanResult, now_utc


# Post-quantum (ML-KEM) and hybrid key-exchange groups offered during the PQ capability probe.
# "?" tells OpenSSL to skip groups the local build does not know instead of failing the whole list.
PQ_PROBE_GROUPS = ":".join(f"?{group}" for group in ["X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024", "X448MLKEM1024", "MLKEM768", "MLKEM1024", "MLKEM512"])
PQ_GROUP_MARKERS = ("MLKEM", "ML-KEM", "KYBER")
CLASSICAL_GROUP_MARKERS = ("X25519", "X448", "SECP", "PRIME256", "P-256", "P-384", "P-521", "BRAINPOOL", "FFDHE", "ECDH", "DH")

PQ_STATUS_DEFAULT = "pq_hybrid_default"
PQ_STATUS_SUPPORTED = "pq_supported_not_preferred"
PQ_STATUS_CLASSICAL = "classical_only"
PQ_STATUS_UNKNOWN = "unknown"


class OpenSSLScanner(BaseScanner):
    name = "openssl"
    timeout_seconds = 12

    async def scan(self, target: str) -> ScanResult:
        started_at = now_utc()
        if find_openssl() is None:
            return ScanResult(
                scanner=self.name,
                target=target,
                scan_status="failed",
                started_at=started_at,
                completed_at=now_utc(),
                raw_output={},
                normalized_output={},
                error_message="OpenSSL was not found. Install Git for Windows or OpenSSL 3.5+, or set OPENSSL_PATH to the openssl program, then restart the backend. Live scans do not fall back to demo data.",
            )

        host, port = parse_target(target)
        if not host:
            return ScanResult(
                scanner=self.name,
                target=target,
                scan_status="failed",
                started_at=started_at,
                completed_at=now_utc(),
                raw_output={},
                normalized_output={},
                error_message="Target must include a hostname.",
            )

        raw_output: dict = {"target": target, "host": host, "port": port, "protocol_attempts": {}}
        observed_versions: list[str] = []
        successful_attempts: list[dict] = []
        protocol_flags = {
            "TLSv1.0": "-tls1",
            "TLSv1.1": "-tls1_1",
            "TLSv1.2": "-tls1_2",
            "TLSv1.3": "-tls1_3",
        }
        for version, flag in protocol_flags.items():
            code, output = await run_openssl(["s_client", "-connect", f"{host}:{port}", "-servername", host, flag, "-brief", "-cipher", "DEFAULT:@SECLEVEL=0"])
            parsed = parse_handshake_output(output)
            raw_output["protocol_attempts"][version] = {"exit_code": code, "output": trim_output(output), "parsed": parsed}
            if code == 0 and is_successful_handshake(output):
                observed_versions.append(version)
                successful_attempts.append({"requested_protocol": version, "output": output, "parsed": parsed})

        code, output = await run_openssl(["s_client", "-connect", f"{host}:{port}", "-servername", host, "-showcerts", "-cipher", "DEFAULT:@SECLEVEL=0"])
        default_parsed = parse_handshake_output(output)
        raw_output["default_handshake"] = {"exit_code": code, "output": trim_output(output), "parsed": default_parsed}
        if code == 0 and is_successful_handshake(output):
            successful_attempts.append({"requested_protocol": "default", "output": output, "parsed": default_parsed})

        if not successful_attempts:
            return ScanResult(
                scanner=self.name,
                target=target,
                scan_status="failed",
                started_at=started_at,
                completed_at=now_utc(),
                raw_output=raw_output,
                normalized_output={},
                error_message="Target was unreachable or TLS handshake failed. Live scans do not fall back to demo data.",
            )

        selected = select_best_handshake(successful_attempts)
        selected_output = selected["output"]
        selected_parsed = selected["parsed"]

        certificate_pem = extract_first_certificate(output) or extract_first_certificate(selected_output)
        certificate = {}
        if certificate_pem:
            cert_code, cert_output = await run_openssl(["x509", "-noout", "-subject", "-issuer", "-dates", "-fingerprint", "-sha256", "-text"], input_text=certificate_pem)
            raw_output["certificate_parse"] = {"exit_code": cert_code, "output": trim_output(cert_output)}
            if cert_code == 0:
                certificate = parse_certificate_text(cert_output)
                certificate["pem"] = certificate_pem
                certificate["openssl_text"] = trim_output(cert_output, 20000)

        negotiated_tls_version = selected_parsed.get("protocol")
        cipher_suite = selected_parsed.get("cipher_suite")
        key_exchange = parse_key_exchange(selected_output, cipher_suite)

        # What a modern client (offering PQ and classical groups) actually gets by default.
        default_group = parse_negotiated_group(output) if code == 0 and is_successful_handshake(output) else None
        default_group = default_group or parse_negotiated_group(selected_output)

        # Does the server accept a handshake when only ML-KEM / hybrid groups are offered?
        pq_code, pq_output = await run_openssl(["s_client", "-connect", f"{host}:{port}", "-servername", host, "-tls1_3", "-brief", "-groups", PQ_PROBE_GROUPS])
        raw_output["pq_probe"] = {"exit_code": pq_code, "groups_offered": PQ_PROBE_GROUPS, "output": trim_output(pq_output)}
        pq_key_exchange = assess_pq_key_exchange(default_group, pq_code, pq_output)
        if pq_key_exchange["status"] == PQ_STATUS_DEFAULT and default_group:
            key_exchange = default_group
        forward_secrecy = infer_forward_secrecy(cipher_suite, key_exchange, negotiated_tls_version)
        deprecated_crypto = detect_deprecated_crypto(observed_versions, cipher_suite, certificate, forward_secrecy, key_exchange)

        return ScanResult(
            scanner=self.name,
            target=target,
            scan_status="completed",
            started_at=started_at,
            completed_at=now_utc(),
            raw_output=raw_output,
            normalized_output={
                "target": target,
                "observed_tls_versions": observed_versions,
                "negotiated_tls_version": negotiated_tls_version,
                "cipher_suite": cipher_suite,
                "certificate": certificate,
                "key_exchange": key_exchange,
                "forward_secrecy": forward_secrecy,
                "deprecated_crypto": deprecated_crypto,
                "key_exchange_group": default_group,
                "pq_key_exchange": pq_key_exchange,
                "handshake_evidence": {
                    "selected_handshake": selected["requested_protocol"],
                    "protocol": negotiated_tls_version,
                    "cipher_suite": cipher_suite,
                    "key_exchange": key_exchange,
                    "forward_secrecy": forward_secrecy,
                },
            },
        )


def find_openssl() -> str | None:
    """Locate the openssl program: OPENSSL_PATH if set, then PATH, then the usual Windows install folders.

    Git for Windows ships openssl but puts only its cmd folder on PATH, so PowerShell and cmd cannot see it.
    """
    configured = get_settings().openssl_path
    if configured:
        return shutil.which(configured)
    on_path = shutil.which("openssl")
    if on_path:
        return on_path
    if os.name != "nt":
        return None
    roots = [Path(os.environ[name]) for name in ("ProgramW6432", "ProgramFiles") if os.environ.get(name)]
    if os.environ.get("LOCALAPPDATA"):
        roots.append(Path(os.environ["LOCALAPPDATA"]) / "Programs")
    git = shutil.which("git")
    git_folders = [Path(git).resolve().parent.parent] if git else []
    git_folders += [root / "Git" for root in roots]
    candidates = [root / "OpenSSL-Win64" / "bin" / "openssl.exe" for root in roots]
    candidates += [folder / sub / "bin" / "openssl.exe" for folder in git_folders for sub in ("mingw64", "ucrt64", "usr")]
    return next((str(path) for path in candidates if path.is_file()), None)


def _run_openssl_blocking(args: list[str], input_text: str | None) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            [find_openssl() or "openssl", *args],
            # Empty stdin gives s_client an immediate EOF, so it closes after the handshake.
            input=(input_text or "").encode("utf-8"),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=OpenSSLScanner.timeout_seconds,
        )
        return completed.returncode, completed.stdout.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return 124, "OpenSSL command timed out."
    except OSError as exc:
        return 1, str(exc)


async def run_openssl(args: list[str], input_text: str | None = None) -> tuple[int, str]:
    # A worker thread works on every event loop. asyncio subprocesses fail with NotImplementedError on
    # Windows when uvicorn runs with --reload (it uses a selector loop without subprocess support).
    return await asyncio.to_thread(_run_openssl_blocking, args, input_text)


def parse_target(target: str) -> tuple[str, int]:
    parsed = urlparse(target if "://" in target else f"//{target}")
    host = parsed.hostname or ""
    port = parsed.port or 443
    return host, port


def is_successful_handshake(output: str) -> bool:
    lowered = output.lower()
    return "cipher" in lowered and "handshake failure" not in lowered and "wrong version number" not in lowered


def trim_output(output: str, limit: int = 12000) -> str:
    return output[-limit:]


def extract_first_certificate(output: str) -> str | None:
    match = re.search(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", output, re.S)
    return match.group(0) if match else None


def parse_value(output: str, pattern: str) -> str | None:
    match = re.search(pattern, output, re.I)
    return match.group(1).strip() if match else None


def parse_handshake_output(output: str) -> dict[str, str | None]:
    return {
        "protocol": parse_protocol(output),
        "cipher_suite": parse_cipher_suite(output),
    }


def parse_protocol(output: str) -> str | None:
    return (
        parse_value(output, r"Protocol\s*:\s*([^\r\n]+)")
        or parse_value(output, r"Protocol version:\s*([^\r\n]+)")
        or parse_value(output, r"New,\s*(TLSv1(?:\.\d)?),")
    )


def parse_cipher_suite(output: str) -> str | None:
    return (
        parse_value(output, r"Ciphersuite:\s*([^\r\n]+)")
        or parse_value(output, r"Cipher\s*:\s*([^\r\n]+)")
        or parse_value(output, r"Cipher is\s*([^\r\n]+)")
        or parse_value(output, r"New,\s*TLSv[^,]+,\s*Cipher is\s*([^\r\n]+)")
    )


def select_best_handshake(successful_attempts: list[dict]) -> dict:
    order = {"TLSv1.3": 4, "TLSv1.2": 3, "TLSv1.1": 2, "TLSv1.0": 1, "default": 0}
    return max(successful_attempts, key=lambda attempt: order.get(attempt["requested_protocol"], 0))


def parse_certificate_text(output: str) -> dict:
    public_key_size = None
    public_key_match = re.search(r"Public-Key:\s*\((\d+) bit\)", output)
    if public_key_match:
        public_key_size = int(public_key_match.group(1))
    return {
        "subject": parse_value(output, r"subject=([^\r\n]+)"),
        "issuer": parse_value(output, r"issuer=([^\r\n]+)"),
        "not_before": parse_value(output, r"notBefore=([^\r\n]+)"),
        "not_after": parse_value(output, r"notAfter=([^\r\n]+)"),
        "signature_algorithm": parse_value(output, r"Signature Algorithm:\s*([^\r\n]+)"),
        "public_key_algorithm": parse_value(output, r"Public Key Algorithm:\s*([^\r\n]+)"),
        "public_key_size": public_key_size,
        "sha256_fingerprint": parse_value(output, r"SHA256 Fingerprint=([^\r\n]+)") or parse_value(output, r"sha256 Fingerprint=([^\r\n]+)"),
    }


def parse_negotiated_group(output: str) -> str | None:
    """Return the key-exchange group name, e.g. X25519MLKEM768 or X25519.

    OpenSSL 3.5+ prints "Negotiated TLS1.3 group: X25519MLKEM768" for hybrid/PQ groups and
    "Peer Temp Key: X25519, 253 bits" (older builds: "Server Temp Key") for classical ones.
    """
    group = parse_value(output, r"Negotiated TLS1\.3 group:\s*([^\r\n]+)")
    if group:
        return group
    temp_key = parse_value(output, r"(?:Server|Peer) Temp Key:\s*([^\r\n]+)")
    if temp_key:
        return temp_key.split(",")[0].strip()
    return None


def classify_group(group: str | None) -> str | None:
    """Classify a key-exchange group as 'pq_hybrid', 'pq_pure', 'classical' or None if unknown."""
    if not group:
        return None
    upper = group.upper()
    if any(marker in upper for marker in PQ_GROUP_MARKERS):
        remainder = upper
        for marker in PQ_GROUP_MARKERS:
            remainder = remainder.replace(marker, "")
        return "pq_hybrid" if any(marker in remainder for marker in CLASSICAL_GROUP_MARKERS) else "pq_pure"
    if any(marker in upper for marker in CLASSICAL_GROUP_MARKERS):
        return "classical"
    return None


def local_openssl_lacks_pq(output: str) -> bool:
    lowered = output.lower()
    return "ssl_conf_cmd" in lowered or "error with command" in lowered or "unknown group" in lowered or "unrecognized" in lowered


def assess_pq_key_exchange(default_group: str | None, pq_probe_code: int, pq_probe_output: str) -> dict:
    default_class = classify_group(default_group)
    probe_group = parse_negotiated_group(pq_probe_output) if pq_probe_code == 0 and is_successful_handshake(pq_probe_output) else None
    probe_class = classify_group(probe_group)
    probe_supported: bool | None = probe_class in {"pq_hybrid", "pq_pure"}
    if probe_group is None and (pq_probe_code == 124 or local_openssl_lacks_pq(pq_probe_output)):
        probe_supported = None

    if default_class in {"pq_hybrid", "pq_pure"}:
        status = PQ_STATUS_DEFAULT
        detail = f"Post-quantum key exchange ({default_group}) is negotiated by default. Recorded traffic is protected against harvest-now-decrypt-later."
    elif probe_supported:
        status = PQ_STATUS_SUPPORTED
        detail = f"Server accepts post-quantum key exchange ({probe_group}) but negotiated classical {default_group or 'key exchange'} by default."
    elif probe_supported is False and default_group:
        status = PQ_STATUS_CLASSICAL
        detail = f"Only classical key exchange ({default_group}) observed; the server rejected all ML-KEM/hybrid groups. Recorded traffic is exposed to harvest-now-decrypt-later."
    else:
        status = PQ_STATUS_UNKNOWN
        detail = "Post-quantum key-exchange support could not be determined (the local OpenSSL may lack ML-KEM support, or the server does not support TLS 1.3)."
        if probe_supported is False and not default_group:
            status = PQ_STATUS_CLASSICAL
            detail = "The server rejected all ML-KEM/hybrid groups; key exchange is classical."

    return {
        "status": status,
        "default_group": default_group,
        "default_group_class": default_class,
        "pq_probe_group": probe_group,
        "pq_probe_supported": probe_supported,
        "detail": detail,
    }


def parse_key_exchange(output: str, cipher_suite: str | None) -> str | None:
    group = parse_value(output, r"Negotiated TLS1\.3 group:\s*([^\r\n]+)")
    if group:
        return group
    key_exchange = parse_value(output, r"(?:Server|Peer) Temp Key:\s*([^\r\n]+)")
    if key_exchange:
        return key_exchange
    if cipher_suite and "ECDHE" in cipher_suite.upper():
        return "ECDHE"
    if cipher_suite and "DHE" in cipher_suite.upper():
        return "DHE"
    if cipher_suite:
        return "RSA or static key exchange inferred from cipher suite"
    return None


def infer_forward_secrecy(cipher_suite: str | None, key_exchange: str | None, negotiated_tls_version: str | None) -> bool | None:
    if negotiated_tls_version == "TLSv1.3":
        return True
    joined = " ".join(value for value in [cipher_suite, key_exchange] if value).upper()
    if "ECDHE" in joined or "DHE" in joined:
        return True
    if cipher_suite or key_exchange:
        return False
    return None


def detect_deprecated_crypto(
    observed_versions: list[str],
    cipher_suite: str | None,
    certificate: dict,
    forward_secrecy: bool | None,
    key_exchange: str | None = None,
) -> list[str]:
    deprecated: list[str] = []
    for version in ["TLSv1.0", "TLSv1.1"]:
        if version in observed_versions:
            deprecated.append(version)
    cipher = (cipher_suite or "").upper()
    if "3DES" in cipher or "DES-CBC3" in cipher:
        deprecated.append("3DES")
    if "RC4" in cipher:
        deprecated.append("RC4")
    signature = (certificate.get("signature_algorithm") or "").lower()
    if "sha1" in signature or "sha-1" in signature:
        deprecated.append("SHA-1 certificate signature")
    key_size = certificate.get("public_key_size")
    key_algorithm = (certificate.get("public_key_algorithm") or "").lower()
    if key_algorithm and "rsa" in key_algorithm and isinstance(key_size, int) and key_size < 2048:
        deprecated.append("weak RSA public key")
    key_exchange_upper = (key_exchange or "").upper()
    dh_match = re.search(r"DH,\s*(\d+)\s*BITS", key_exchange_upper)
    if dh_match and int(dh_match.group(1)) < 2048:
        deprecated.append("weak DH parameters")
    if forward_secrecy is False:
        deprecated.append("missing forward secrecy")
    return deprecated
