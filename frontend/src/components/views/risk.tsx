import { Asset, OrganizationRisk, RiskScore } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreRing, AssetRiskRow, ProvisionalScores } from "@/components/common";

export function RiskView({
  orgRisk,
  risks,
  assets,
}: {
  orgRisk: OrganizationRisk | null;
  risks: Record<number, RiskScore>;
  assets: Asset[];
}) {
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Quantum Risk</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
            <ScoreRing score={Math.round(orgRisk?.total_score ?? 0)} label={orgRisk?.risk_label ?? "Low"} />
            <div>
              <p className="text-sm leading-6 text-muted-foreground">
                {orgRisk?.rationale ?? "No organization score yet."}
              </p>
              <ProvisionalScores risks={Object.values(risks)} />
              <div className="mt-5 grid gap-3 md:grid-cols-2">
                {Object.values(risks).map((risk) => (
                  <AssetRiskRow
                    key={risk.asset_id}
                    asset={assets.find((item) => item.id === risk.asset_id)}
                    risk={risk}
                  />
                ))}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
