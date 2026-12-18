import { Asset, Finding } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { unique } from "@/lib/risk-math";
import { FilterSelect, Badge, Empty } from "@/components/common";

export function FindingsView({
  findings,
  allFindings,
  assets,
  filters,
  setters,
}: {
  findings: Finding[];
  allFindings: Finding[];
  assets: Asset[];
  filters: { severity: string; category: string; assetFilter: string; quantum: string };
  setters: {
    setSeverity: (value: string) => void;
    setCategory: (value: string) => void;
    setAssetFilter: (value: string) => void;
    setQuantum: (value: string) => void;
  };
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Findings</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="mb-4 grid gap-3 md:grid-cols-4">
          <FilterSelect
            label="Severity"
            value={filters.severity}
            options={unique(allFindings.map((item) => item.severity))}
            onChange={setters.setSeverity}
          />
          <FilterSelect
            label="Category"
            value={filters.category}
            options={unique(allFindings.map((item) => item.category))}
            onChange={setters.setCategory}
          />
          <FilterSelect
            label="Asset"
            value={filters.assetFilter}
            options={assets.map((item) => item.asset_name)}
            onChange={setters.setAssetFilter}
          />
          <FilterSelect
            label="Quantum Relevance"
            value={filters.quantum}
            options={unique(allFindings.map((item) => item.quantum_relevance))}
            onChange={setters.setQuantum}
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1100px] border-collapse text-left text-sm">
            <thead className="text-muted-foreground">
              <tr className="border-b border-border">
                <th className="py-3 pr-4">Asset</th>
                <th className="py-3 pr-4">Finding</th>
                <th className="py-3 pr-4">Category</th>
                <th className="py-3 pr-4">Severity</th>
                <th className="py-3 pr-4">Quantum Relevance</th>
                <th className="py-3 pr-4">Evidence</th>
                <th className="py-3 pr-4">Recommendation</th>
              </tr>
            </thead>
            <tbody>
              {findings.map((finding) => (
                <FindingRow
                  key={finding.id}
                  finding={finding}
                  asset={assets.find((item) => item.id === finding.asset_id)}
                />
              ))}
            </tbody>
          </table>
          {findings.length === 0 && <Empty text="No findings match the current filters." />}
        </div>
      </CardContent>
    </Card>
  );
}

export function FindingRow({ finding, asset }: { finding: Finding; asset?: Asset }) {
  return (
    <tr className="border-b border-border/70 align-top">
      <td className="py-3 pr-4">
        <p className="font-medium">{asset?.asset_name ?? "Unknown"}</p>
        <p className="text-xs text-muted-foreground">{asset?.hostname}</p>
      </td>
      <td className="py-3 pr-4">{finding.title}</td>
      <td className="py-3 pr-4">{finding.category}</td>
      <td className="py-3 pr-4">
        <Badge label={finding.severity} />
      </td>
      <td className="py-3 pr-4">{finding.quantum_relevance}</td>
      <td className="py-3 pr-4 text-muted-foreground">{finding.evidence}</td>
      <td className="py-3 pr-4 text-muted-foreground">{finding.recommendation}</td>
    </tr>
  );
}
