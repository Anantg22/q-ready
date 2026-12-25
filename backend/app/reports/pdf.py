from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DISCLAIMER = "Q-Ready provides an assessment and governance-alignment aid. It does not constitute legal advice, regulatory certification, or a compliance determination."


def _p(text: Any, limit: int | None = None) -> str:
    value = "" if text is None else str(text)
    value = " ".join(value.split())
    if limit and len(value) > limit:
        value = value[: limit - 3].rstrip() + "..."
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _table(rows: list[list[Any]], widths: list[float] | None = None) -> Table:
    table = Table([[Paragraph(_p(cell, 420), getSampleStyleSheet()["BodyText"]) for cell in row] for row in rows], colWidths=widths, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0b1f33")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#9fb3c8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return table


def build_quantum_readiness_pdf(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="CoverTitle", parent=styles["Title"], fontSize=24, leading=30, textColor=colors.HexColor("#082033"), alignment=TA_CENTER, spaceAfter=20))
    styles.add(ParagraphStyle(name="SectionTitle", parent=styles["Heading1"], fontSize=15, leading=19, textColor=colors.HexColor("#0b4f71"), spaceBefore=14, spaceAfter=8))
    styles.add(ParagraphStyle(name="Small", parent=styles["BodyText"], fontSize=8, leading=10, textColor=colors.HexColor("#43566b")))

    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=0.55 * inch, leftMargin=0.55 * inch, topMargin=0.55 * inch, bottomMargin=0.55 * inch)
    story: list[Any] = []

    story.append(Spacer(1, 0.7 * inch))
    story.append(Paragraph("Q-Ready Quantum Readiness Assessment", styles["CoverTitle"]))
    story.append(Paragraph(_p(data["organization"]["name"]), styles["Heading2"]))
    story.append(Paragraph(f"Generated: {_p(data['date'])}", styles["BodyText"]))
    story.append(Spacer(1, 0.3 * inch))
    story.append(_table([
        ["Overall Score", "Risk Level", "Assets", "Critical Findings", "High Findings", "HNDL-Exposed Assets"],
        [data["overall_score"], data["risk_label"], data["asset_count"], data["critical_findings"], data["high_findings"], data["hndl_exposed_assets"]],
    ], [1.05 * inch] * 6))
    story.append(PageBreak())

    def section(title: str) -> None:
        story.append(Paragraph(title, styles["SectionTitle"]))

    section("Executive Summary")
    story.append(Paragraph(_p(data["executive_summary"]), styles["BodyText"]))

    section("Organization Profile")
    org = data["organization"]
    story.append(_table([["Name", "Type", "Industry"], [org["name"], org["organization_type"], org["industry"]]], [2.2 * inch, 1.7 * inch, 2.3 * inch]))

    section("Overall Quantum Risk")
    story.append(Paragraph(_p(data["risk_rationale"]), styles["BodyText"]))
    provisional = [risk["asset"] for risk in data["risks"] if risk["scan_evidence"] != "current"]
    if provisional:
        story.append(Paragraph(_p(f"Provisional scores (no current scan evidence): {', '.join(provisional)}."), styles["BodyText"]))

    section("Asset Inventory")
    rows = [["Asset", "Hostname", "Type", "Sensitivity", "Horizon", "Criticality", "Exposure"]]
    for asset in data["assets"]:
        rows.append([asset["asset_name"], asset["hostname"], asset["asset_type"], asset["data_sensitivity"], asset["confidentiality_horizon"], asset["business_criticality"], asset["internet_exposure"]])
    story.append(_table(rows, [1.0 * inch, 1.2 * inch, 0.8 * inch, 0.9 * inch, 0.8 * inch, 0.85 * inch, 0.8 * inch]))

    section("Critical Findings")
    severe = [f for f in data["findings"] if f["severity"] in {"Critical", "High"}]
    if severe:
        story.append(_table([["Asset", "Finding", "Severity", "Evidence", "Recommendation"]] + [[f["asset"], f["title"], f["severity"], f["evidence"], f["recommendation"]] for f in severe], [0.9 * inch, 1.25 * inch, 0.65 * inch, 1.7 * inch, 1.8 * inch]))
    else:
        story.append(Paragraph("No critical or high findings were observed in the current evidence set.", styles["BodyText"]))

    section("Harvest-Now-Decrypt-Later Exposure")
    hndl_rows = [["Asset", "Level", "Rationale", "Recommended Action"]]
    for risk in data["risks"]:
        hndl_rows.append([risk["asset"], risk["hndl"]["level"], risk["hndl"]["rationale"], risk["hndl"]["recommended_action"]])
    story.append(_table(hndl_rows, [1.0 * inch, 0.65 * inch, 2.7 * inch, 1.9 * inch]))

    section("Migration Deadlines (Mosca's Inequality)")
    story.append(Paragraph("Migration must finish before data protected today could be decrypted: years the data must stay secret (X) plus years to migrate (Y) must not exceed the years until a cryptographically relevant quantum computer (Z). Confidentiality deadlines are also capped at 2029, the reported non-binding RBI Q-SAFE goal, as a planning assumption.", styles["Small"]))
    mosca_rows = [["Asset", "Status", "Start By", "Complete By", "X / Y / Z", "Applies To"]]
    for risk in data["risks"]:
        mosca = risk.get("mosca")
        if mosca:
            mosca_rows.append([risk["asset"], mosca["status"], mosca["start_by_year"], mosca["complete_by_year"], f"{mosca['shelf_life_years']} / {mosca['migration_years']} / {mosca['threat_year']}", mosca["applies_to"]])
    story.append(_table(mosca_rows, [1.6 * inch, 0.8 * inch, 0.75 * inch, 0.9 * inch, 1.0 * inch, 1.15 * inch]))

    section("Cryptographic Posture")
    crypto_rows = [["Asset", "Modern Classical", "Legacy/Deprecated", "Quantum-Sensitive Public Key", "Evidence"]]
    for risk in data["risks"]:
        classification = risk["crypto_classification"]
        crypto_rows.append([risk["asset"], ", ".join(classification["modern_classical"]), ", ".join(classification["legacy_deprecated"]), ", ".join(classification["quantum_sensitive_public_key"]), "; ".join(classification["evidence"][:4])])
    story.append(_table(crypto_rows, [1.0 * inch, 1.0 * inch, 1.0 * inch, 1.25 * inch, 2.0 * inch]))

    section("Asset Findings")
    if data["findings"]:
        rows = [["Asset", "Category", "Finding", "Severity", "Evidence", "Recommendation"]]
        rows.extend([[f["asset"], f["category"], f["title"], f["severity"], f["evidence"], f["recommendation"]] for f in data["findings"]])
        story.append(_table(rows, [0.8 * inch, 0.8 * inch, 1.0 * inch, 0.65 * inch, 1.5 * inch, 1.55 * inch]))
    else:
        story.append(Paragraph("No scanner-backed findings are currently recorded.", styles["BodyText"]))

    section("Third-Party Post-Quantum Readiness")
    vendors = data.get("vendors") or []
    if vendors:
        story.append(Paragraph("Vendors are assessed on scan evidence from their service endpoints and on their own attestations, and their target year is checked against the deadlines of the assets that depend on them.", styles["Small"]))
        rows = [["Vendor", "Category", "Status", "Score", "Evidence", "Required By", "Vendor Target", "Top Action"]]
        for vendor in vendors:
            assessment = vendor["assessment"]
            top = assessment["actions"][0]["title"] if assessment["actions"] else "-"
            rows.append([vendor["name"], vendor["category"], assessment["status"], assessment["score"], assessment["evidence_basis"], assessment["required_by_year"], vendor["pq_target_year"] or "-", top])
        story.append(_table(rows, [0.95 * inch, 0.8 * inch, 0.65 * inch, 0.45 * inch, 0.95 * inch, 0.6 * inch, 0.6 * inch, 1.2 * inch]))
    else:
        story.append(Paragraph("No vendors have been registered for this organization.", styles["BodyText"]))

    section("Governance Alignment")
    story.append(Paragraph(DISCLAIMER, styles["Small"]))
    if data["governance"]:
        rows = [["Asset", "Governance Area", "Mapping Type", "Potential Alignment Area", "Evidence"]]
        for item in data["governance"]:
            rows.append([item["asset"], item["governance_area"], item["mapping_type"], item["rbi_aligned_area"], item["evidence"]])
        story.append(_table(rows, [0.85 * inch, 1.0 * inch, 0.9 * inch, 2.2 * inch, 1.25 * inch]))
    else:
        story.append(Paragraph("No governance-alignment mappings are currently available.", styles["BodyText"]))

    section("Prioritized Migration Roadmap")
    if data["roadmap"]:
        rows = [["Timeframe", "Priority", "Asset", "Action", "Impact", "Effort", "Rationale"]]
        for item in data["roadmap"]:
            rows.append([item["timeframe"], item["priority"], item["asset"], item["title"], item["impact"], item["effort"], item["rationale"]])
        story.append(_table(rows, [0.75 * inch, 0.6 * inch, 0.8 * inch, 1.1 * inch, 0.6 * inch, 0.6 * inch, 1.8 * inch]))
    else:
        story.append(Paragraph("No roadmap items are currently available.", styles["BodyText"]))

    section("Methodology")
    story.append(Paragraph("Q-Ready uses passive public TLS and certificate inspection, deterministic finding normalization, deterministic quantum-risk scoring, deterministic HNDL analysis, and rule-based roadmap and governance mapping. AI, when configured, is restricted to narrative wording from structured facts and cannot create findings, evidence, severity, or risk scores.", styles["BodyText"]))

    section("Limitations and Disclaimer")
    story.append(Paragraph("This assessment covers submitted public assets only. It does not perform internal network scanning, exploitation, credential attacks, packet interception, or intrusive vulnerability testing. Results depend on reachable targets and observed scanner evidence. " + DISCLAIMER, styles["BodyText"]))

    doc.build(story)
