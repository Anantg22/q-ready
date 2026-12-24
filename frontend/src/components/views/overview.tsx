import { Activity, AlertTriangle, Layers3, LockKeyhole } from "lucide-react";

import { Asset, Finding, Organization, OrganizationRisk, RiskScore, ScanResult } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { zeroDimensions, averageDimensions } from "@/lib/risk-math";
import {
  ProvisionalScores,
  Metric,
  ScoreRing,
  Dimension,
  Empty,
  AssetRiskRow,
  FindingSnippet,
} from "@/components/common";

export function Overview({
  organization,
  orgRisk,
  assets,
  critical,
  high,
  hndl,
  latest,
  risks,
  findings,
}: {
  organization: Organization;
  orgRisk: OrganizationRisk | null;
  assets: Asset[];
  critical: number;
  high: number;
  hndl: number;
  latest?: ScanResult;
  risks: Record<number, RiskScore>;
  findings: Finding[];
}) {
  const score = Math.round(orgRisk?.total_score ?? 0);
  const label = orgRisk?.risk_label ?? "Low";
  const dims = orgRisk?.asset_scores.length ? averageDimensions(orgRisk.asset_scores) : zeroDimensions;
  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
        <Card>
          <CardHeader>
            <CardTitle>{organization.name}</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
              <ScoreRing score={score} label={label} />
              <div>
                <p className="text-sm uppercase text-muted-foreground">Quantum Risk</p>
                <p className="mt-2 text-2xl font-semibold tracking-normal">{label}</p>
                <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground">
                  {orgRisk?.rationale ?? "Create assets and run scans to calculate a deterministic quantum-risk score."}
                </p>
                <ProvisionalScores risks={Object.values(risks)} />
              </div>
            </div>
          </CardContent>
        </Card>
        <div className="grid gap-4 sm:grid-cols-2">
          <Metric label="Assets" value={assets.length} icon={Layers3} />
          <Metric label="Critical Findings" value={critical} icon={AlertTriangle} tone="critical" />
          <Metric label="High Findings" value={high} icon={Activity} tone="high" />
          <Metric label="HNDL-Exposed Assets" value={hndl} icon={LockKeyhole} tone="high" />
        </div>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Risk Breakdown</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 lg:grid-cols-5">
            <Dimension label="Internet Exposure" value={dims.internet_exposure_score} />
            <Dimension label="Crypto Weakness" value={dims.crypto_weakness_score} />
            <Dimension label="Confidentiality Horizon" value={dims.confidentiality_horizon_score} />
            <Dimension label="Business Criticality" value={dims.business_criticality_score} />
            <Dimension label="Crypto Agility" value={dims.crypto_agility_score} />
          </div>
          <p className="mt-5 text-sm text-muted-foreground">
            Latest scan: {latest ? `${latest.scanner} scan, ${latest.scan_status}` : "No scan yet"}. Findings are
            evidence-backed; no scanner evidence is invented by the UI.
          </p>
        </CardContent>
      </Card>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Highest Risk Assets</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {Object.values(risks)
              .sort((a, b) => b.total_score - a.total_score)
              .slice(0, 4)
              .map((risk) => (
                <AssetRiskRow
                  key={risk.asset_id}
                  asset={assets.find((item) => item.id === risk.asset_id)}
                  risk={risk}
                />
              ))}
            {Object.keys(risks).length === 0 && <Empty text="No risk scores yet." />}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Recent Evidence</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {findings.slice(0, 4).map((finding) => (
              <FindingSnippet
                key={finding.id}
                finding={finding}
                asset={assets.find((item) => item.id === finding.asset_id)}
              />
            ))}
            {findings.length === 0 && <Empty text="Run scans to populate scanner-backed findings." />}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
