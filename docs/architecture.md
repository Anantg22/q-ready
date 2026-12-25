# Q-Ready Architecture

Q-Ready uses a monorepo with a Next.js frontend and FastAPI backend. Product logic is split into scanner, scoring, roadmap, governance, CBOM, PQC demo and report layers behind a REST API.

## Frontend

The frontend lives in `frontend/`. It owns the user interface: intake, dashboards, asset views, findings tables, roadmap views, and report previews. It communicates with the backend through REST APIs and does not run scanner, scoring, or roadmap logic locally.

## Backend

The backend lives in `backend/`. It owns API routing, validation, configuration, persistence, scan orchestration, normalization, scoring coordination, roadmap generation, and report production.

Endpoints are listed in the README and at `/docs` when the backend is running.

## Database

SQLAlchemy and SQLite store organizations, assets, scan_results, findings, risk_scores, roadmap_items, reports, and governance_mappings.

## Scanner Layer

Scanner code lives in `backend/app/scanners/`. The OpenSSL scanner collects TLS versions, cipher suite, certificate, and the negotiated key-exchange group, then makes a second handshake offering only ML-KEM/hybrid groups to classify post-quantum support. It stays independent from scoring.

## Scoring Layer

Scoring code lives in `backend/app/scoring/`. It should consume structured findings and business context, then produce transparent risk data. It must remain independent from the frontend.

## Roadmap Layer

Roadmap code lives in `backend/app/roadmap/`. It should consume structured findings and risk scores rather than raw scanner output.

## Report Layer

Report code lives in `backend/app/reports/` and uses ReportLab. Reports should consume structured evidence, scores, roadmap items, and governance mappings.

## Separation Of Concerns

The intended flow is scanner -> structured findings -> scoring -> risk data -> roadmap -> reports. The REST API is the boundary between frontend and backend.
## Risk Scoring Layer

The risk engine is deterministic and does not use an LLM. It combines normalized asset metadata and scanner findings with fixed weights: internet exposure 25%, cryptographic weakness 25%, confidentiality horizon 20%, business criticality 15%, and crypto agility readiness risk 15%.

Organization risk uses a risk-weighted average rather than a simple mean or maximum. Each asset score is multiplied by a label weight before averaging: Low=1.0, Moderate=1.2, High=1.6, Critical=2.0. This keeps every asset visible while giving high-risk and critical assets greater influence.

## Migration Roadmap Layer

The roadmap engine is deterministic and does not use an LLM. It consumes asset metadata, normalized findings, deterministic risk scores, HNDL status, and crypto classification. It emits prioritized actions across Immediate, Short Term, Medium Term, and Long Term timeframes. Roadmap items are regenerated from current evidence through `GET /api/organizations/{id}/roadmap` and persisted in `roadmap_items` for downstream report usage.

## Governance Alignment Layer

Governance alignment is a configurable assessment aid. Mapping rules live in `backend/app/governance/mapping_config.py` so RBI/SEBI/IFSCA-aligned language can be updated without changing scanner or scoring logic. The API uses careful language such as "Potential alignment area" and includes this disclaimer: "Q-Ready provides an assessment and governance-alignment aid. It does not constitute legal advice, regulatory certification, or a compliance determination."

## Report And Narrative Layer

PDF reports are generated with ReportLab from structured backend facts: organization profile, assets, findings, deterministic risk scores, HNDL analysis, cryptographic classification, governance mappings, and roadmap items. The report API stores generated report metadata in `reports` and serves the PDF through a download endpoint.

`ReportNarrativeGenerator` defines the AI boundary. The deterministic generator is the default and requires no external service. The optional LLM generator may only improve narrative wording from structured facts; it must not perform vulnerability detection, scanner interpretation, severity calculation, risk scoring, evidence generation, or roadmap creation.

## Post-Quantum Layers

HNDL exposure is driven by key establishment: an asset that negotiates ML-KEM hybrid key exchange by default is not HNDL-exposed, even when its certificate is still classical. `backend/app/scoring/mosca.py` turns data shelf life (X) and crypto-agility-based migration time (Y) into start-by and complete-by years against a configurable threat year (Z, `QUANTUM_THREAT_YEAR`), capped at 2029, the reported Q-SAFE goal, as a planning assumption.

`backend/app/cbom/` exports a CycloneDX 1.6 Cryptography Bill of Materials from the latest scans. `backend/app/pqc/` holds the reference quantum-safe payment protocol (hybrid ECDSA P-256 + ML-DSA-65 signatures, hybrid X25519 + ML-KEM-768 encryption) and its benchmark, built on the `cryptography` package.

## Vendor Readiness Layer

`backend/app/vendors/readiness.py` scores third parties from scan evidence (the vendor endpoint's PQ key-exchange status) and attestations (roadmap, target year, hybrid TLS, PQ signatures, CBOM, contract clause). The vendor's target year is compared with the earliest Mosca complete-by year among the assets that depend on it. A verified PQ endpoint meets the key-exchange deadline regardless of the stated target. Vendors appear as CycloneDX services in the CBOM and in the PDF report.

Live scans run OpenSSL in a worker thread rather than an asyncio subprocess, because asyncio subprocesses are unavailable on Windows when uvicorn runs with `--reload`.
