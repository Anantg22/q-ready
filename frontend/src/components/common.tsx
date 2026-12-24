import { Activity, RefreshCw, ShieldCheck } from "lucide-react";

import { Asset, Finding, RiskScore } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export const inputClass =
  "w-full rounded-md border border-border bg-[#091727] px-3 py-2 text-sm outline-none focus:border-cyan-300";

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-2 text-sm">
      <span className="text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

export function SelectField({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return (
    <Field label={label}>
      <select className={inputClass} value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((item) => (
          <option key={item}>{item}</option>
        ))}
      </select>
    </Field>
  );
}

export function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return (
    <Field label={label}>
      <select className={inputClass} value={value} onChange={(event) => onChange(event.target.value)}>
        <option>All</option>
        {options.map((item) => (
          <option key={item}>{item}</option>
        ))}
      </select>
    </Field>
  );
}

export function Metric({
  label,
  value,
  icon: Icon,
  tone,
}: {
  label: string;
  value: number | string;
  icon: typeof Activity;
  tone?: "critical" | "high";
}) {
  return (
    <Card>
      <CardContent className="flex items-center justify-between p-5">
        <div>
          <p className="text-sm text-muted-foreground">{label}</p>
          <p
            className={`mt-2 text-3xl font-semibold tracking-normal ${tone === "critical" ? "text-red-200" : tone === "high" ? "text-amber-200" : ""}`}
          >
            {value}
          </p>
        </div>
        <Icon className="h-5 w-5 text-cyan-300" aria-hidden="true" />
      </CardContent>
    </Card>
  );
}

export function ScoreRing({ score, label }: { score: number; label: string }) {
  const color =
    label === "Critical" ? "#fca5a5" : label === "High" ? "#fde68a" : label === "Moderate" ? "#67e8f9" : "#86efac";
  return (
    <div
      className="relative flex h-52 w-52 shrink-0 items-center justify-center rounded-full"
      style={{ background: `conic-gradient(${color} ${Math.min(score, 100)}%, rgba(148,163,184,0.16) 0)` }}
    >
      <div className="flex h-40 w-40 flex-col items-center justify-center rounded-full bg-[#07111f]">
        <span className="text-5xl font-semibold tracking-normal">{score}</span>
        <span className="mt-1 text-sm font-semibold uppercase" style={{ color }}>
          {label}
        </span>
        <span className="text-xs text-muted-foreground">Quantum Risk</span>
      </div>
    </div>
  );
}

export function Dimension({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="mb-2 flex items-center justify-between text-sm">
        <span className="text-muted-foreground">{label}</span>
        <span className="font-medium">{Math.round(value)}</span>
      </div>
      <div className="h-2 rounded-full bg-muted">
        <div className="h-2 rounded-full bg-cyan-300" style={{ width: `${Math.min(Math.max(value, 0), 100)}%` }} />
      </div>
    </div>
  );
}

export function Info({ label, value }: { label: string; value?: string | number | null }) {
  return (
    <div className="rounded-md border border-border bg-[#091727] p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 break-words text-sm font-medium">{value || "Not available"}</p>
    </div>
  );
}

export function Badge({ label }: { label: string }) {
  const tone = label.includes("Critical")
    ? "border-red-300/40 bg-red-400/10 text-red-100"
    : label.includes("High")
      ? "border-amber-300/40 bg-amber-400/10 text-amber-100"
      : label.includes("Moderate") || label.includes("Medium")
        ? "border-cyan-300/40 bg-cyan-400/10 text-cyan-100"
        : "border-emerald-300/40 bg-emerald-400/10 text-emerald-100";
  return <span className={`inline-flex rounded-md border px-2 py-1 text-xs ${tone}`}>{label}</span>;
}

export function EmptyWorkspace({ onStart }: { onStart: () => void }) {
  return (
    <Card>
      <CardContent className="flex min-h-56 flex-col items-center justify-center p-8 text-center">
        <ShieldCheck className="h-8 w-8 text-cyan-300" aria-hidden="true" />
        <h2 className="mt-4 text-xl font-semibold tracking-normal">Start an assessment</h2>
        <p className="mt-2 max-w-xl text-sm text-muted-foreground">
          Create an organization and add public assets to begin scanner-backed quantum readiness analysis.
        </p>
        <Button type="button" className="mt-5" onClick={onStart}>
          Start Assessment
        </Button>
      </CardContent>
    </Card>
  );
}

export function Loading() {
  return (
    <Card>
      <CardContent className="flex min-h-40 items-center gap-3 p-6 text-sm text-muted-foreground">
        <RefreshCw className="h-4 w-4 animate-spin text-cyan-300" aria-hidden="true" />
        Loading backend intelligence...
      </CardContent>
    </Card>
  );
}

export function Empty({ text }: { text: string }) {
  return <p className="py-4 text-sm text-muted-foreground">{text}</p>;
}

export function Status({ message, error }: { message: string; error: string }) {
  return (
    <div
      className={`mb-4 rounded-md border px-4 py-3 text-sm ${error ? "border-red-400/40 bg-red-950/30 text-red-100" : "border-cyan-400/30 bg-cyan-400/10 text-cyan-100"}`}
    >
      {error || message}
    </div>
  );
}

const provisionalReason = {
  current: "",
  failed: "The latest scan failed, so this score does not reflect the endpoint's current TLS configuration.",
  not_scanned: "Not scanned yet, so this score is based only on the asset details entered.",
};

/** Organization-level warning when some asset scores have no current scan behind them. */
export function ProvisionalScores({ risks }: { risks: RiskScore[] }) {
  const count = risks.filter((risk) => risk.scan_evidence !== "current").length;
  if (!count) return null;
  return (
    <p className="mt-3 text-sm text-amber-200">
      Provisional: {count} of {risks.length} asset scores have no current scan evidence.
    </p>
  );
}

export function AssetRiskRow({ asset, risk }: { asset?: Asset; risk: RiskScore }) {
  return (
    <div className="rounded-md border border-border bg-[#091727] p-3 text-sm">
      <div className="flex items-center justify-between gap-3">
        <div>
          <p className="font-medium">{asset?.asset_name ?? `Asset ${risk.asset_id}`}</p>
          <p className="text-xs text-muted-foreground">
            HNDL {risk.hndl.level}
            {risk.crypto_classification.post_quantum_key_exchange?.length ? " · PQ key exchange" : ""}
          </p>
          {risk.mosca && (
            <p className="text-xs text-muted-foreground">
              Mosca: {risk.mosca.status} · start by {risk.mosca.start_by_year}
            </p>
          )}
          {risk.scan_evidence !== "current" && (
            <p className="text-xs text-amber-200">
              Provisional: {risk.scan_evidence === "failed" ? "latest scan failed" : "not scanned"}
            </p>
          )}
        </div>
        <Badge label={`${Math.round(risk.total_score)} ${risk.risk_label}`} />
      </div>
    </div>
  );
}

export function FindingSnippet({ finding, asset }: { finding: Finding; asset?: Asset }) {
  return (
    <div className="rounded-md border border-border bg-[#091727] p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium">{finding.title}</p>
        <Badge label={finding.severity} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        {asset?.asset_name ?? "Unknown asset"} - {finding.category} - {finding.quantum_relevance}
      </p>
      <p className="mt-2 leading-6 text-muted-foreground">Evidence: {finding.evidence}</p>
      <p className="mt-1 leading-6 text-muted-foreground">Recommendation: {finding.recommendation}</p>
    </div>
  );
}

export function RiskDimensions({ risk }: { risk: RiskScore }) {
  return (
    <div className="space-y-4">
      {risk.scan_evidence !== "current" && (
        <p className="rounded-md border border-amber-300/40 bg-amber-400/10 p-3 text-sm text-amber-100">
          Provisional score. {provisionalReason[risk.scan_evidence]}
        </p>
      )}
      <Dimension label="Internet Exposure" value={risk.internet_exposure_score} />
      <Dimension label="Crypto Weakness" value={risk.crypto_weakness_score} />
      <Dimension label="Confidentiality Horizon" value={risk.confidentiality_horizon_score} />
      <Dimension label="Business Criticality" value={risk.business_criticality_score} />
      <Dimension label="Crypto Agility" value={risk.crypto_agility_score} />
      <div className="rounded-md border border-border bg-[#091727] p-3 text-sm">
        <p className="font-medium text-cyan-100">Crypto Classification</p>
        <p className="mt-2 leading-6 text-muted-foreground">{risk.crypto_classification.summary}</p>
        <p className="mt-2 text-xs text-muted-foreground">
          Modern classical: {risk.crypto_classification.modern_classical.join(", ") || "Not observed"}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          Legacy/deprecated: {risk.crypto_classification.legacy_deprecated.join(", ") || "None observed"}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          Quantum-sensitive public key:{" "}
          {risk.crypto_classification.quantum_sensitive_public_key.join(", ") || "Not observed"}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          Post-quantum key exchange:{" "}
          {risk.crypto_classification.post_quantum_key_exchange?.join(", ") || "Not observed"} (
          {(
            {
              pq_hybrid_default: "PQ hybrid by default",
              pq_supported_not_preferred: "PQ supported, not preferred",
              classical_only: "classical only",
              unknown: "unknown",
            } as Record<string, string>
          )[risk.crypto_classification.pq_key_exchange_status ?? "unknown"] ?? "unknown"}
          )
        </p>
        {risk.mosca && (
          <p className="mt-1 text-xs text-muted-foreground">
            Migration deadline (Mosca): <span className="font-semibold text-foreground">{risk.mosca.status}</span> ·
            start by {risk.mosca.start_by_year}, complete by {risk.mosca.complete_by_year} ({risk.mosca.applies_to})
          </p>
        )}
        <p className="mt-2 text-xs text-muted-foreground">
          Evidence: {risk.crypto_classification.evidence.slice(0, 5).join(" | ") || "No scanner evidence yet"}
        </p>
      </div>
      <div className="rounded-md border border-border bg-[#091727] p-3 text-sm">
        <p className="font-medium text-cyan-100">
          HNDL: {risk.hndl.level} ({Math.round(risk.hndl.score)})
        </p>
        <p className="mt-2 leading-6 text-muted-foreground">{risk.hndl.rationale}</p>
        <ul className="mt-2 space-y-1 text-xs text-muted-foreground">
          {risk.hndl.contributing_evidence.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
        <p className="mt-2 text-xs text-muted-foreground">Recommended action: {risk.hndl.recommended_action}</p>
      </div>
    </div>
  );
}
