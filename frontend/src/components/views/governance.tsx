import { OrganizationGovernance } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, Empty } from "@/components/common";

export function GovernanceView({ governance }: { governance: OrganizationGovernance | null }) {
  const mappings = governance?.mappings ?? [];
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Governance Alignment</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="rounded-md border border-amber-300/30 bg-amber-300/10 p-3 text-sm leading-6 text-amber-50">
            {governance?.disclaimer ??
              "Q-Ready provides an assessment and governance-alignment aid. It does not constitute legal advice, regulatory certification, or a compliance determination."}
          </p>
          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {mappings.map((mapping) => (
              <GovernanceCard key={mapping.id} mapping={mapping} />
            ))}
            {mappings.length === 0 && (
              <Empty text="Run scans and calculate risk to populate governance-alignment aids." />
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export function GovernanceCard({ mapping }: { mapping: OrganizationGovernance["mappings"][number] }) {
  return (
    <div className="rounded-md border border-border bg-[#091727] p-4 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium capitalize">{mapping.governance_area}</p>
          <p className="mt-1 text-xs text-muted-foreground">{mapping.asset}</p>
        </div>
        <Badge label={mapping.mapping_type} />
      </div>
      <p className="mt-3 leading-6 text-muted-foreground">{mapping.rationale}</p>
      <p className="mt-2 leading-6 text-muted-foreground">
        Evidence: {mapping.evidence || "Structured asset and risk metadata."}
      </p>
      <div className="mt-3 grid gap-2 text-xs text-muted-foreground">
        <p>{mapping.rbi_aligned_area}</p>
        <p>{mapping.sebi_aligned_area}</p>
        <p>{mapping.ifsca_aligned_area}</p>
      </div>
    </div>
  );
}
