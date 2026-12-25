# Q-Ready

**Find a bank's quantum exposure, set a migration deadline for every system, and show the quantum-safe fix working.**

Q-Ready is a post-quantum readiness platform for banks, NBFCs and fintechs. It scans live endpoints for post-quantum
key exchange and inventories the cryptography it finds as a CycloneDX CBOM. It scores harvest-now-decrypt-later
exposure, sets per-system migration deadlines with Mosca's inequality, and demonstrates a quantum-safe payment protocol
with real ML-KEM and ML-DSA.

## Why now

- **RBI Q-SAFE.** RBI set up the Quantum Secure and Adaptive Financial Ecosystem committee in May 2026. Its terms of
  reference cover a cryptographic inventory through a Cryptography Bill of Materials (CBOM), crypto agility, the most
  vulnerable systems, and vendor readiness. News coverage of its December 2026 report describes a proposed, non-binding
  goal of post-quantum adoption in financial services by 2029. Q-Ready uses 2029 as a planning assumption, not as a
  regulatory deadline.
- **NIST.** FIPS 203 (ML-KEM) and FIPS 204 (ML-DSA) are final standards. NIST's transition guidance deprecates RSA and
  ECC in 2030 and disallows them in 2035.
- **Harvest now, decrypt later.** Payment, KYC and loan data must stay confidential for years. Traffic recorded today
  over a classical key exchange can be decrypted once a quantum computer exists.

## What it does

| Capability | What you get |
|---|---|
| **Post-quantum TLS detection** | Every scan makes two handshakes: a default one, and one that offers only ML-KEM and hybrid groups. Each endpoint is labelled `pq_hybrid_default`, `pq_supported_not_preferred`, `classical_only` or `unknown`. Example: cloudflare.com and google.com negotiate `X25519MLKEM768`, while github.com is classical only. |
| **HNDL risk** | Exposure is driven by the key exchange, not the certificate. Hybrid ML-KEM removes harvest-now-decrypt-later exposure even when the certificate is still ECDSA. |
| **Mosca migration deadlines** | Each asset gets "start by" and "complete by" years from X (how long data must stay secret) + Y (migration time) > Z (the quantum threat year, configurable, default 2035), capped at 2029, the reported Q-SAFE goal, as a planning assumption. Status is Overdue, Start now, Plan now or On track. |
| **Third-party PQ readiness** | A vendor register for CDNs, payment gateways, core banking, HSMs and similar suppliers. Each vendor's endpoint scan (evidence) is compared with its answers (attestation), and contradictions are flagged. Its PQ target year is checked against the Mosca deadline of the assets that depend on it, so vendors are rated Blocking, At risk, On track or Ready, with concrete actions for each. |
| **CBOM export** | A CycloneDX 1.6 cryptographic-asset BOM with protocols, key exchanges, certificates and algorithms. Each entry carries NIST quantum security levels, PQ status and the Mosca deadline. |
| **Quantum-safe payment demo** | An ISO 20022-style payment signed with hybrid ECDSA P-256 + ML-DSA-65 and encrypted with hybrid X25519 + ML-KEM-768. The demo shows tamper detection, simulates a harvest-now-decrypt-later attacker, and benchmarks hybrid against classical. |
| **Migration roadmap and governance** | Prioritised, evidence-linked actions, such as enabling `X25519MLKEM768` or planning ML-DSA certificates. Includes RBI/SEBI/IFSCA alignment aids and a board-ready PDF report. |

### Measured cost of the quantum-safe payment protocol

These are single-core timings on a developer laptop; run `GET /api/pqc/benchmark` on your own hardware.

| Per payment | Classical | Hybrid PQ |
|---|---|---|
| Sign + verify + key establishment | ~0.25 ms | ~0.9 ms |
| Bytes added per message | ~100 B | ~4.5 KB |
| Throughput | | **~1,000+ payments/second/core** |

Hybrid protection adds under 1 ms per payment. This speaks to the common concern that new cryptography could slow
down real-time payments.

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

Then open http://localhost:3000. Click **Explore Demo** for a seeded assessment, or open **Quantum-Safe Payments** for
the protocol demo. For live scans, the backend needs OpenSSL 3.5 or newer, which is the first version with ML-KEM. On Windows, the copy inside Git for Windows is found
automatically if it is recent enough; set `OPENSSL_PATH` to use another one.

### Local development

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows; use source .venv/bin/activate elsewhere
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```bash
cd frontend
npm install
npm run dev
```

### Tests

```bash
cd backend && pytest            # scanner, PQ detection, scoring, Mosca, CBOM, PQC protocol, API
cd frontend && npm run typecheck
```

## Key API endpoints

| Endpoint | Purpose |
|---|---|
| `POST /api/assets/{id}/scan` with `{"scanner": "openssl"}` | Live TLS and post-quantum scan (`"demo"` for deterministic profiles) |
| `GET /api/organizations/{id}/risk` | Risk, HNDL and Mosca deadline per asset |
| `GET /api/organizations/{id}/roadmap` | Prioritised migration actions |
| `GET /api/organizations/{id}/cbom` | CycloneDX 1.6 CBOM download (vendors included as services) |
| `DELETE /api/organizations/{id}` | Delete an organization with all its assets, scans, vendors and report PDFs |
| `GET/POST /api/organizations/{id}/vendors` | Vendor register with PQ readiness assessments |
| `POST /api/vendors/{id}/scan` | Scan a vendor endpoint to verify its key-exchange claims |
| `POST /api/organizations/{id}/reports` | Board-ready PDF |
| `POST /api/pqc/payment-demo` | Hybrid-signed, hybrid-encrypted payment, with tamper and HNDL tests |
| `GET /api/pqc/benchmark` | Classical vs hybrid timings and sizes |

Interactive docs are at http://localhost:8000/docs.

## Design principles

- **Evidence first.** Live scans never fall back to demo data. Every finding records the scanner output it came from.
- **Deterministic scoring.** No LLM decides findings, scores or roadmap items. An optional LLM may only reword the
  report summary.
- **Evidence over claims.** Vendor answers count as self-attested until a scan verifies them, and a scan overrides a contradicting claim.
- **Honest limits.** Q-Ready sees the public endpoint only: TLS on websites and APIs. HSMs, card PKI, internal
  messaging and stored data need internal inventory, which the CBOM format is designed to absorb. The payment protocol
  is a reference demonstration, not a production protocol. Governance mappings are assessment aids, not compliance
  determinations.

See [docs/architecture.md](docs/architecture.md) for the layer design.
