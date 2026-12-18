"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { AlertTriangle, Plus, Radar, Trash2, Truck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, Asset, Vendor, VendorPayload, VendorPortfolio } from "@/lib/api";

const inputClass =
  "w-full rounded-md border border-border bg-[#091727] px-3 py-2 text-sm outline-none focus:border-cyan-300";
const categories = [
  "CDN / WAF",
  "Payment gateway",
  "Core banking",
  "Cloud provider",
  "HSM / key management",
  "Card network",
  "KYC / identity",
  "Payment messaging",
  "SaaS",
  "Other",
];
const dataAccess = ["None", "Internal data", "Customer personal data", "Payment data"];
const criticalities = ["Low", "Medium", "High", "Critical"];
const roadmaps = ["Published", "Shared privately", "None", "Unknown"];
const support = ["Yes", "Planned", "No", "Unknown"];

const statusTone: Record<string, string> = {
  Blocking: "border-red-300/40 bg-red-400/10 text-red-100",
  "At risk": "border-amber-300/40 bg-amber-400/10 text-amber-100",
  "On track": "border-cyan-300/40 bg-cyan-400/10 text-cyan-100",
  Ready: "border-emerald-300/40 bg-emerald-400/10 text-emerald-100",
};

const scanLabel: Record<string, string> = {
  pq_hybrid_default: "PQ hybrid by default",
  pq_supported_not_preferred: "PQ supported, not preferred",
  classical_only: "Classical only",
  unknown: "Unknown",
  "not scanned": "Not scanned",
  "scan failed": "Scan failed",
};

const emptyVendor: VendorPayload = {
  name: "",
  category: "Payment gateway",
  service_endpoint: null,
  data_access: "Payment data",
  criticality: "High",
  supported_asset_ids: [],
  pq_roadmap: "Unknown",
  pq_target_year: null,
  hybrid_tls_support: "Unknown",
  pq_signature_support: "Unknown",
  cbom_provided: false,
  crypto_agility_clause: false,
  contract_renewal_year: null,
  notes: null,
};

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="text-muted-foreground">{label}</span>
      {children}
    </label>
  );
}

function Select({ value, options, onChange }: { value: string; options: string[]; onChange: (value: string) => void }) {
  return (
    <select className={inputClass} value={value} onChange={(event) => onChange(event.target.value)}>
      {options.map((option) => (
        <option key={option}>{option}</option>
      ))}
    </select>
  );
}

const toYear = (value: string) => (value.trim() ? Number(value) : null);

function VendorCard({
  vendor,
  assets,
  busy,
  onScan,
  onDelete,
}: {
  vendor: Vendor;
  assets: Asset[];
  busy: boolean;
  onScan: (mode: "demo" | "openssl") => void;
  onDelete: () => void;
}) {
  const a = vendor.assessment;
  const linked = vendor.supported_asset_ids.map(
    (id) => assets.find((asset) => asset.id === id)?.asset_name ?? `Asset ${id}`,
  );
  return (
    <div className="rounded-md border border-border bg-[#091727] p-4 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="font-semibold">{vendor.name}</p>
          <p className="text-xs text-muted-foreground">
            {vendor.category} · {vendor.data_access} · {vendor.criticality} criticality
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`inline-flex rounded-md border px-2 py-1 text-xs ${statusTone[a.status]}`}>{a.status}</span>
          <span className="text-xs text-muted-foreground">{a.score}/100</span>
        </div>
      </div>

      <div className="mt-3 grid gap-2 text-xs text-muted-foreground md:grid-cols-2">
        <p>
          Evidence: <span className="text-foreground">{a.evidence_basis}</span>
        </p>
        <p>
          Endpoint scan:{" "}
          <span className="text-foreground">
            {scanLabel[a.scan_pq_status] ?? a.scan_pq_status}
            {vendor.key_exchange_group ? ` (${vendor.key_exchange_group})` : ""}
          </span>
        </p>
        <p>
          Required by: <span className="text-foreground">{a.required_by_year}</span> ({a.required_by_source})
        </p>
        <p>
          Vendor PQ target: <span className="text-foreground">{vendor.pq_target_year ?? "not given"}</span>
          {a.deadline_gap_years && a.deadline_gap_years > 0 ? (
            <span className="text-red-300"> · {a.deadline_gap_years} yr late</span>
          ) : null}
        </p>
        <p className="md:col-span-2">Supports: {linked.length ? linked.join(", ") : "no linked assets"}</p>
      </div>

      {a.contradictions.map((text) => (
        <p
          key={text}
          className="mt-3 flex items-start gap-2 rounded-md border border-amber-300/40 bg-amber-400/10 p-2 text-xs text-amber-100"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          {text}
        </p>
      ))}

      {a.actions.length > 0 && (
        <ul className="mt-3 space-y-1 text-xs">
          {a.actions.slice(0, 3).map((action) => (
            <li key={action.title}>
              <span className="font-medium text-foreground">
                [{action.priority}] {action.title}:
              </span>{" "}
              <span className="text-muted-foreground">{action.description}</span>
            </li>
          ))}
          {a.actions.length > 3 && <li className="text-muted-foreground">+{a.actions.length - 3} more action(s)</li>}
        </ul>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        {vendor.service_endpoint && (
          <>
            <Button type="button" onClick={() => onScan("openssl")} disabled={busy}>
              <Radar className="h-4 w-4" aria-hidden="true" />
              Live scan {vendor.service_endpoint}
            </Button>
            <Button type="button" variant="secondary" onClick={() => onScan("demo")} disabled={busy}>
              Demo scan
            </Button>
          </>
        )}
        <Button type="button" variant="secondary" onClick={onDelete} disabled={busy}>
          <Trash2 className="h-4 w-4" aria-hidden="true" />
          Remove
        </Button>
      </div>
      {vendor.scan_error && <p className="mt-2 text-xs text-red-300">{vendor.scan_error}</p>}
    </div>
  );
}

export function VendorReadiness({ orgId, assets }: { orgId: number; assets: Asset[] }) {
  const [portfolio, setPortfolio] = useState<VendorPortfolio | null>(null);
  const [form, setForm] = useState<VendorPayload>(emptyVendor);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setPortfolio(await api.listVendors(orgId));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Vendors could not be loaded");
    }
  }, [orgId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function run(task: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try {
      await task();
      await load();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void run(async () => {
      await api.createVendor(orgId, { ...form, service_endpoint: form.service_endpoint?.trim() || null });
      setForm(emptyVendor);
    });
  }

  const set = <K extends keyof VendorPayload>(key: K, value: VendorPayload[K]) =>
    setForm((current) => ({ ...current, [key]: value }));
  const toggleAsset = (id: number) =>
    set(
      "supported_asset_ids",
      form.supported_asset_ids.includes(id)
        ? form.supported_asset_ids.filter((item) => item !== id)
        : [...form.supported_asset_ids, id],
    );
  const counts = portfolio?.status_counts ?? {};

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Third-party post-quantum readiness</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm leading-6 text-muted-foreground">
            A payment flow is only as quantum-safe as the CDN, gateway or core-banking vendor that carries it. Each
            vendor is judged on scan evidence from its endpoint and on what it attests, and its PQ target year is
            checked against the migration deadline of the assets that depend on it. RBI&apos;s Q-SAFE committee asks
            institutions to assess exactly this.
          </p>
          <div className="grid gap-3 md:grid-cols-4">
            {["Blocking", "At risk", "On track", "Ready"].map((status) => (
              <div key={status} className={`rounded-md border p-3 ${statusTone[status]}`}>
                <p className="text-xs">{status}</p>
                <p className="mt-1 text-2xl font-semibold">{counts[status] ?? 0}</p>
              </div>
            ))}
          </div>
          {portfolio && portfolio.blocking_vendors.length > 0 && (
            <p className="text-sm text-red-200">Blocking your migration: {portfolio.blocking_vendors.join(", ")}</p>
          )}
          {error && <p className="text-sm text-red-300">{error}</p>}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Vendors</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-3 xl:grid-cols-2">
          {portfolio?.vendors.map((vendor) => (
            <VendorCard
              key={vendor.id}
              vendor={vendor}
              assets={assets}
              busy={busy}
              onScan={(mode) => run(() => api.scanVendor(vendor.id, mode))}
              onDelete={() => run(() => api.deleteVendor(vendor.id))}
            />
          ))}
          {portfolio && portfolio.vendors.length === 0 && (
            <p className="py-4 text-sm text-muted-foreground">
              No vendors yet. Add the third parties your assets depend on.
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Add vendor</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4">
            <div className="grid gap-3 md:grid-cols-3">
              <Field label="Vendor name">
                <input
                  required
                  className={inputClass}
                  value={form.name}
                  onChange={(e) => set("name", e.target.value)}
                />
              </Field>
              <Field label="Category">
                <Select value={form.category} options={categories} onChange={(v) => set("category", v)} />
              </Field>
              <Field label="Service endpoint (hostname, optional)">
                <input
                  className={inputClass}
                  placeholder="api.vendor.example"
                  value={form.service_endpoint ?? ""}
                  onChange={(e) => set("service_endpoint", e.target.value)}
                />
              </Field>
              <Field label="Data the vendor handles">
                <Select value={form.data_access} options={dataAccess} onChange={(v) => set("data_access", v)} />
              </Field>
              <Field label="Criticality">
                <Select value={form.criticality} options={criticalities} onChange={(v) => set("criticality", v)} />
              </Field>
              <Field label="PQ roadmap">
                <Select value={form.pq_roadmap} options={roadmaps} onChange={(v) => set("pq_roadmap", v)} />
              </Field>
              <Field label="Vendor PQ target year">
                <input
                  type="number"
                  min={2024}
                  max={2050}
                  className={inputClass}
                  value={form.pq_target_year ?? ""}
                  onChange={(e) => set("pq_target_year", toYear(e.target.value))}
                />
              </Field>
              <Field label="Hybrid TLS (ML-KEM) support">
                <Select
                  value={form.hybrid_tls_support}
                  options={support}
                  onChange={(v) => set("hybrid_tls_support", v)}
                />
              </Field>
              <Field label="PQ signature (ML-DSA) support">
                <Select
                  value={form.pq_signature_support}
                  options={support}
                  onChange={(v) => set("pq_signature_support", v)}
                />
              </Field>
              <Field label="Contract renewal year">
                <input
                  type="number"
                  min={2024}
                  max={2060}
                  className={inputClass}
                  value={form.contract_renewal_year ?? ""}
                  onChange={(e) => set("contract_renewal_year", toYear(e.target.value))}
                />
              </Field>
            </div>
            <div className="flex flex-wrap gap-4 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.cbom_provided}
                  onChange={(e) => set("cbom_provided", e.target.checked)}
                />
                Vendor provided a CBOM
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={form.crypto_agility_clause}
                  onChange={(e) => set("crypto_agility_clause", e.target.checked)}
                />
                Contract has a PQ / crypto-agility clause
              </label>
            </div>
            {assets.length > 0 && (
              <fieldset className="space-y-2 text-sm">
                <legend className="text-muted-foreground">Assets that depend on this vendor</legend>
                <div className="flex flex-wrap gap-3">
                  {assets.map((asset) => (
                    <label key={asset.id} className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={form.supported_asset_ids.includes(asset.id)}
                        onChange={() => toggleAsset(asset.id)}
                      />
                      {asset.asset_name}
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
            <Button type="submit" disabled={busy}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              Add vendor
            </Button>
          </form>
        </CardContent>
      </Card>

      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <Truck className="h-4 w-4" aria-hidden="true" />
        Vendor answers are self-attested until a scan verifies them. Vendors also appear as services in the CBOM export
        and in the PDF report.
      </p>
    </div>
  );
}
