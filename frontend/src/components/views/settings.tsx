import { FormEvent, useState } from "react";
import { Trash2 } from "lucide-react";

import { Organization } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Info, inputClass } from "@/components/common";

export function SettingsView({
  organization,
  assetCount,
  deleteOrganization,
  busy,
}: {
  organization: Organization;
  assetCount: number;
  deleteOrganization: () => Promise<void>;
  busy: boolean;
}) {
  const [confirming, setConfirming] = useState(false);
  const [typed, setTyped] = useState("");
  const matches = typed.trim() === organization.name.trim();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!matches) return;
    await deleteOrganization();
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Organization</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 md:grid-cols-4">
          <Info label="Name" value={organization.name} />
          <Info label="Type" value={organization.organization_type} />
          <Info label="Industry" value={organization.industry || "Not given"} />
          <Info label="Assets" value={assetCount} />
        </CardContent>
      </Card>
      <Card className="border-red-400/30">
        <CardHeader>
          <CardTitle>Delete organization</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <p className="leading-6 text-muted-foreground">
            Permanently deletes <span className="font-medium text-foreground">{organization.name}</span> and everything
            in it: assets, scan results, findings, risk scores, roadmap, governance mappings, vendors and generated PDF
            reports. This cannot be undone.
          </p>
          {!confirming ? (
            <Button
              type="button"
              variant="secondary"
              className="text-red-200 hover:bg-red-500/20"
              onClick={() => setConfirming(true)}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Delete organization…
            </Button>
          ) : (
            <form className="space-y-3" onSubmit={submit}>
              <label className="block space-y-2">
                <span className="text-muted-foreground">
                  Type <span className="font-medium text-foreground">{organization.name}</span> to confirm
                </span>
                <input
                  className={inputClass + " max-w-md"}
                  value={typed}
                  onChange={(event) => setTyped(event.target.value)}
                  autoFocus
                  autoComplete="off"
                  aria-label="Organization name to confirm deletion"
                />
              </label>
              <div className="flex flex-wrap gap-3">
                <Button type="submit" className="bg-red-500 text-white hover:bg-red-400" disabled={!matches || busy}>
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                  {busy ? "Deleting…" : "Delete permanently"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setConfirming(false);
                    setTyped("");
                  }}
                >
                  Cancel
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
