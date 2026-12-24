import pytest

from app.pqc.payment_protocol import (
    RecipientKeys, SignerKeys, canonical_bytes, hybrid_decrypt, hybrid_encrypt, hybrid_sign, hybrid_verify,
    quantum_attacker_attempt, sample_payment,
)


def test_hybrid_signature_accepts_original_and_rejects_tampering() -> None:
    keys = SignerKeys.generate()
    message = sample_payment("1000.00")
    signature = hybrid_sign(keys, canonical_bytes(message))

    assert hybrid_verify(keys, canonical_bytes(message), signature)["accepted"] is True
    tampered = hybrid_verify(keys, canonical_bytes(dict(message, amount="9000.00")), signature)
    assert tampered == {"ecdsa_p256": False, "ml_dsa_65": False, "accepted": False}


def test_hybrid_signature_needs_both_algorithms() -> None:
    keys = SignerKeys.generate()
    data = canonical_bytes(sample_payment())
    signature = hybrid_sign(keys, data)
    signature.mldsa = bytes(len(signature.mldsa))  # forged post-quantum half

    result = hybrid_verify(keys, data, signature)
    assert result["ecdsa_p256"] is True
    assert result["accepted"] is False


def test_hybrid_encryption_round_trip_and_quantum_attacker_fails() -> None:
    recipient = RecipientKeys.generate()
    envelope, secrets = hybrid_encrypt(recipient, b"payment")

    assert hybrid_decrypt(recipient, envelope) == b"payment"
    assert len(envelope.mlkem_ciphertext) == 1088
    assert quantum_attacker_attempt(envelope, secrets["x25519"]) is False


def test_pqc_api(client) -> None:
    demo = client.post("/api/pqc/payment-demo", json={"amount": "500.00", "tamper_amount": "50000.00"}).json()
    assert demo["signature"]["verification"]["accepted"] is True
    assert demo["tamper_test"]["verification"]["accepted"] is False
    assert demo["harvest_now_decrypt_later_simulation"] == {
        "scenario": demo["harvest_now_decrypt_later_simulation"]["scenario"],
        "classical_only_channel_decrypted": True,
        "hybrid_channel_decrypted": False,
    }

    bench = client.get("/api/pqc/benchmark", params={"iterations": 10}).json()
    assert {row["operation"] for row in bench["rows"]} == {"Sign payment", "Verify payment", "Key establishment (sender)"}
    assert bench["per_payment_hybrid_ms"] > 0


@pytest.mark.parametrize("amount", ["abc", "-5", "0", "0.00", "", "1.234", "1e5", "NaN", "\u0967\u0968"])
def test_payment_demo_rejects_invalid_amounts(client, amount: str) -> None:
    for body in ({"amount": amount}, {"amount": "100.00", "tamper_amount": amount}):
        response = client.post("/api/pqc/payment-demo", json=body)
        assert response.status_code == 422
        assert "positive number" in response.json()["detail"]


def test_payment_demo_rejects_unchanged_tamper_amount_and_allows_skipping_it(client) -> None:
    same = client.post("/api/pqc/payment-demo", json={"amount": "100", "tamper_amount": "100.00"})
    assert same.status_code == 422
    assert "must differ" in same.json()["detail"]
    skipped = client.post("/api/pqc/payment-demo", json={"amount": "100", "tamper_amount": None})
    assert skipped.status_code == 200
    assert skipped.json()["tamper_test"] is None
