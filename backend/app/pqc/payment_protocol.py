"""Quantum-safe payment message protocol (demonstration).

Shows how a bank can protect a payment instruction today against a future quantum attacker:

* Integrity and authenticity: a hybrid signature. The canonical message is signed with ECDSA P-256 and
  with ML-DSA-65 (FIPS 204). A receiver accepts it only if BOTH verify, so it stays secure while either
  algorithm is unbroken: classical security today, post-quantum security later.
* Confidentiality: hybrid key establishment. X25519 and ML-KEM-768 (FIPS 203) shared secrets are combined
  with HKDF-SHA256 into one AES-256-GCM key. Recording the ciphertext today does not help an attacker who
  later breaks X25519 with a quantum computer, because the ML-KEM secret is still needed.

This is a reference demonstration of the construction, not a production protocol: keys are generated per
request, and there is no key distribution, certificate validation or replay protection.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, mldsa, mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

SIGNATURE_CONTEXT = b"q-ready/payment-signature/v1"
KDF_INFO = b"q-ready/payment-encryption/v1"


def sample_payment(amount: str = "250000.00", debtor: str = "Q-Ready Demo Bank", creditor: str = "Example Exporters Pvt Ltd") -> dict[str, Any]:
    """A payment instruction loosely shaped like an ISO 20022 pacs.008 credit transfer."""
    return {
        "msg_type": "pacs.008",
        "msg_id": "QREADY-DEMO-0001",
        "created_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "amount": amount,
        "currency": "INR",
        "debtor": {"name": debtor, "account": "XXXXXX1234", "ifsc": "QRDY0000001"},
        "creditor": {"name": creditor, "account": "XXXXXX9876", "ifsc": "EXMP0000002"},
        "purpose": "Trade settlement",
    }


def canonical_bytes(message: dict[str, Any]) -> bytes:
    return json.dumps(message, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


# --- Hybrid signature ---------------------------------------------------------------------------------

@dataclass
class SignerKeys:
    ecdsa: ec.EllipticCurvePrivateKey
    mldsa: mldsa.MLDSA65PrivateKey

    @classmethod
    def generate(cls) -> "SignerKeys":
        return cls(ec.generate_private_key(ec.SECP256R1()), mldsa.MLDSA65PrivateKey.generate())


@dataclass
class HybridSignature:
    ecdsa: bytes
    mldsa: bytes


def hybrid_sign(keys: SignerKeys, data: bytes) -> HybridSignature:
    to_sign = SIGNATURE_CONTEXT + data
    return HybridSignature(
        ecdsa=keys.ecdsa.sign(to_sign, ec.ECDSA(hashes.SHA256())),
        mldsa=keys.mldsa.sign(to_sign),
    )


def hybrid_verify(keys: SignerKeys, data: bytes, signature: HybridSignature) -> dict[str, bool]:
    to_verify = SIGNATURE_CONTEXT + data
    results = {}
    try:
        keys.ecdsa.public_key().verify(signature.ecdsa, to_verify, ec.ECDSA(hashes.SHA256()))
        results["ecdsa_p256"] = True
    except InvalidSignature:
        results["ecdsa_p256"] = False
    try:
        keys.mldsa.public_key().verify(signature.mldsa, to_verify)
        results["ml_dsa_65"] = True
    except InvalidSignature:
        results["ml_dsa_65"] = False
    results["accepted"] = results["ecdsa_p256"] and results["ml_dsa_65"]
    return results


# --- Hybrid key establishment and encryption ----------------------------------------------------------

@dataclass
class RecipientKeys:
    x25519: x25519.X25519PrivateKey
    mlkem: mlkem.MLKEM768PrivateKey

    @classmethod
    def generate(cls) -> "RecipientKeys":
        return cls(x25519.X25519PrivateKey.generate(), mlkem.MLKEM768PrivateKey.generate())


@dataclass
class HybridEnvelope:
    x25519_ephemeral_public: bytes
    mlkem_ciphertext: bytes
    nonce: bytes
    ciphertext: bytes


def _raw_public(key: x25519.X25519PublicKey) -> bytes:
    return key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def combine_secrets(mlkem_secret: bytes, x25519_secret: bytes, transcript: bytes) -> bytes:
    """Derive one key from both secrets. Breaking only one of the two key exchanges reveals nothing."""
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=KDF_INFO + transcript).derive(mlkem_secret + x25519_secret)


def hybrid_encrypt(recipient: RecipientKeys, plaintext: bytes) -> tuple[HybridEnvelope, dict[str, bytes]]:
    ephemeral = x25519.X25519PrivateKey.generate()
    ephemeral_public = _raw_public(ephemeral.public_key())
    x25519_secret = ephemeral.exchange(recipient.x25519.public_key())
    mlkem_secret, mlkem_ciphertext = recipient.mlkem.public_key().encapsulate()
    key = combine_secrets(mlkem_secret, x25519_secret, ephemeral_public + mlkem_ciphertext)
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, None)
    envelope = HybridEnvelope(ephemeral_public, mlkem_ciphertext, nonce, ciphertext)
    # Returned only so the demo can simulate what a quantum attacker would learn.
    secrets = {"x25519": x25519_secret, "mlkem": mlkem_secret}
    return envelope, secrets


def hybrid_decrypt(recipient: RecipientKeys, envelope: HybridEnvelope) -> bytes:
    ephemeral_public = x25519.X25519PublicKey.from_public_bytes(envelope.x25519_ephemeral_public)
    x25519_secret = recipient.x25519.exchange(ephemeral_public)
    mlkem_secret = recipient.mlkem.decapsulate(envelope.mlkem_ciphertext)
    key = combine_secrets(mlkem_secret, x25519_secret, envelope.x25519_ephemeral_public + envelope.mlkem_ciphertext)
    return AESGCM(key).decrypt(envelope.nonce, envelope.ciphertext, None)


def quantum_attacker_attempt(envelope: HybridEnvelope, broken_x25519_secret: bytes) -> bool:
    """Simulate harvest-now-decrypt-later: the attacker recorded the envelope and, years later, a quantum
    computer gives them the X25519 shared secret. Without the ML-KEM secret they must guess it."""
    guessed_mlkem_secret = os.urandom(32)
    key = combine_secrets(guessed_mlkem_secret, broken_x25519_secret, envelope.x25519_ephemeral_public + envelope.mlkem_ciphertext)
    try:
        AESGCM(key).decrypt(envelope.nonce, envelope.ciphertext, None)
        return True
    except InvalidTag:
        return False


def classical_only_attacker_attempt(plaintext: bytes) -> bool:
    """The same attack on a classical-only X25519 channel: once the X25519 secret is known, the session key
    follows directly from it, so the recorded message can be decrypted."""
    recipient = x25519.X25519PrivateKey.generate()
    ephemeral = x25519.X25519PrivateKey.generate()
    secret = ephemeral.exchange(recipient.public_key())
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=KDF_INFO).derive(secret)
    nonce = os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, None)
    # Attacker side: the quantum computer recovered `secret`.
    attacker_key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=KDF_INFO).derive(secret)
    return AESGCM(attacker_key).decrypt(nonce, ciphertext, None) == plaintext


# --- Demo and benchmark -------------------------------------------------------------------------------

def run_payment_demo(amount: str = "250000.00", tamper_amount: str | None = None) -> dict[str, Any]:
    message = sample_payment(amount)
    data = canonical_bytes(message)

    signer = SignerKeys.generate()
    signature = hybrid_sign(signer, data)
    verification = hybrid_verify(signer, data, signature)

    tampered = None
    if tamper_amount is not None:
        altered = dict(message, amount=tamper_amount)
        tampered = {
            "altered_field": "amount",
            "original": amount,
            "altered_to": tamper_amount,
            "verification": hybrid_verify(signer, canonical_bytes(altered), signature),
        }

    recipient = RecipientKeys.generate()
    signed_payload = json.dumps({"message": message, "signature": {"ecdsa_p256": signature.ecdsa.hex(), "ml_dsa_65": signature.mldsa.hex()}}).encode()
    envelope, secrets = hybrid_encrypt(recipient, signed_payload)
    decrypted_ok = hybrid_decrypt(recipient, envelope) == signed_payload

    return {
        "message": message,
        "canonical_size_bytes": len(data),
        "signature": {
            "scheme": "Hybrid ECDSA P-256 + ML-DSA-65 (FIPS 204); both must verify",
            "ecdsa_p256_bytes": len(signature.ecdsa),
            "ml_dsa_65_bytes": len(signature.mldsa),
            "ecdsa_p256_public_key_bytes": len(signer.ecdsa.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.CompressedPoint)),
            "ml_dsa_65_public_key_bytes": len(signer.mldsa.public_key().public_bytes_raw()),
            "verification": verification,
        },
        "tamper_test": tampered,
        "encryption": {
            "scheme": "Hybrid X25519 + ML-KEM-768 (FIPS 203) -> HKDF-SHA256 -> AES-256-GCM",
            "x25519_ephemeral_public_bytes": len(envelope.x25519_ephemeral_public),
            "ml_kem_768_ciphertext_bytes": len(envelope.mlkem_ciphertext),
            "encrypted_payload_bytes": len(envelope.ciphertext),
            "recipient_decrypted_ok": decrypted_ok,
        },
        "harvest_now_decrypt_later_simulation": {
            "scenario": "An attacker records the encrypted payment today. Years later a quantum computer recovers the X25519 shared secret.",
            "classical_only_channel_decrypted": classical_only_attacker_attempt(signed_payload),
            "hybrid_channel_decrypted": quantum_attacker_attempt(envelope, secrets["x25519"]),
        },
        "disclaimer": "Reference demonstration of the construction. Keys are generated per request; not a production protocol.",
    }


@dataclass
class BenchmarkRow:
    operation: str
    classical_ms: float
    hybrid_ms: float
    overhead_ms: float
    classical_bytes: int
    hybrid_bytes: int


def _time_ms(func, iterations: int) -> float:
    start = time.perf_counter()
    for _ in range(iterations):
        func()
    return (time.perf_counter() - start) * 1000 / iterations


def run_benchmark(iterations: int = 200) -> dict[str, Any]:
    iterations = max(10, min(iterations, 2000))
    data = canonical_bytes(sample_payment())
    signer = SignerKeys.generate()
    recipient = RecipientKeys.generate()
    ecdsa_sig = signer.ecdsa.sign(SIGNATURE_CONTEXT + data, ec.ECDSA(hashes.SHA256()))
    hybrid_sig = hybrid_sign(signer, data)
    ecdsa_pub = signer.ecdsa.public_key()

    def classical_verify() -> None:
        ecdsa_pub.verify(ecdsa_sig, SIGNATURE_CONTEXT + data, ec.ECDSA(hashes.SHA256()))

    def classical_kex() -> None:
        x25519.X25519PrivateKey.generate().exchange(recipient.x25519.public_key())

    def hybrid_kex() -> None:
        x25519.X25519PrivateKey.generate().exchange(recipient.x25519.public_key())
        recipient.mlkem.public_key().encapsulate()

    rows = [
        BenchmarkRow("Sign payment", _time_ms(lambda: signer.ecdsa.sign(SIGNATURE_CONTEXT + data, ec.ECDSA(hashes.SHA256())), iterations),
                     _time_ms(lambda: hybrid_sign(signer, data), iterations), 0, len(ecdsa_sig), len(hybrid_sig.ecdsa) + len(hybrid_sig.mldsa)),
        BenchmarkRow("Verify payment", _time_ms(classical_verify, iterations),
                     _time_ms(lambda: hybrid_verify(signer, data, hybrid_sig), iterations), 0, len(ecdsa_sig), len(hybrid_sig.ecdsa) + len(hybrid_sig.mldsa)),
        BenchmarkRow("Key establishment (sender)", _time_ms(classical_kex, iterations), _time_ms(hybrid_kex, iterations), 0, 32, 32 + 1088),
    ]
    for row in rows:
        row.classical_ms = round(row.classical_ms, 4)
        row.hybrid_ms = round(row.hybrid_ms, 4)
        row.overhead_ms = round(row.hybrid_ms - row.classical_ms, 4)

    per_payment_hybrid = sum(row.hybrid_ms for row in rows)
    per_payment_classical = sum(row.classical_ms for row in rows)
    return {
        "iterations": iterations,
        "rows": [asdict(row) for row in rows],
        "per_payment_classical_ms": round(per_payment_classical, 4),
        "per_payment_hybrid_ms": round(per_payment_hybrid, 4),
        "hybrid_payments_per_second_per_core": int(1000 / per_payment_hybrid) if per_payment_hybrid else None,
        "note": "Single-threaded timings on this machine for sign + verify + sender key establishment per payment. Bytes are signature or key-exchange material added to each message.",
    }
