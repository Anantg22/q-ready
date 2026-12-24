import { FormEvent } from "react";
import { Building2, CheckCircle2, Play, Plus } from "lucide-react";

import { Asset, AssetPayload, Finding, NormalizedOutput, OrganizationPayload, RiskScore, ScanResult } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ScanStage,
  orgTypes,
  assetTypes,
  sensitivities,
  horizons,
  criticalities,
  exposures,
  agilities,
  stages,
} from "@/lib/options";
import {
  inputClass,
  Field,
  SelectField,
  Info,
  EmptyWorkspace,
  Empty,
  FindingSnippet,
  RiskDimensions,
} from "@/components/common";

/** Shown until the first organization exists; every other view needs one. */
export function FirstOrganization(props: Parameters<typeof OrgForm>[0]) {
  return (
    <Card className="mx-auto max-w-xl">
      <CardHeader>
        <CardTitle>Create your first organization</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <p className="text-sm leading-6 text-muted-foreground">
          An organization holds the assets, vendors and reports of one assessment. You can add assets next.
        </p>
        <OrgForm {...props} />
      </CardContent>
    </Card>
  );
}

export function AssetsView(props: {
  assets: Asset[];
  selected: Asset | null;
  risk?: RiskScore;
  scan?: ScanResult;
  findings: Finding[];
  orgForm: OrganizationPayload;
  assetForm: AssetPayload;
  setOrgForm: (value: OrganizationPayload) => void;
  setAssetForm: (value: AssetPayload) => void;
  createOrg: (event: FormEvent<HTMLFormElement>) => void;
  createAsset: (event: FormEvent<HTMLFormElement>) => void;
  selectAsset: (id: number) => void;
  runScan: (id: number, scanner?: "demo" | "openssl") => void;
  busy: boolean;
  scanStage: ScanStage;
}) {
  return (
    <div className="grid gap-4 xl:grid-cols-[0.8fr_1.2fr]">
      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>Create Organization</CardTitle>
          </CardHeader>
          <CardContent>
            <OrgForm {...props} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Add Asset</CardTitle>
          </CardHeader>
          <CardContent>
            <AssetFormView {...props} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Assets</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {props.assets.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => props.selectAsset(item.id)}
                className={`w-full rounded-md border px-3 py-3 text-left text-sm transition-colors ${props.selected?.id === item.id ? "border-cyan-300 bg-cyan-400/10" : "border-border bg-card hover:bg-muted"}`}
              >
                <span className="block font-medium">{item.asset_name}</span>
                <span className="text-xs text-muted-foreground">{item.hostname}</span>
              </button>
            ))}
            {props.assets.length === 0 && <Empty text="No assets yet. Create an asset to begin scanning." />}
          </CardContent>
        </Card>
      </div>
      {props.selected ? (
        <AssetDetail
          asset={props.selected}
          risk={props.risk}
          scan={props.scan}
          findings={props.findings}
          runScan={props.runScan}
          busy={props.busy}
          scanStage={props.scanStage}
        />
      ) : (
        <EmptyWorkspace onStart={() => undefined} />
      )}
    </div>
  );
}

export function AssetDetail({
  asset,
  risk,
  scan,
  findings,
  runScan,
  busy,
  scanStage,
}: {
  asset: Asset;
  risk?: RiskScore;
  scan?: ScanResult;
  findings: Finding[];
  runScan: (id: number, scanner?: "demo" | "openssl") => void;
  busy: boolean;
  scanStage: ScanStage;
}) {
  const normalized = scan?.normalized_output ?? null;
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>{asset.asset_name}</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <Info label="Hostname" value={asset.hostname} />
            <Info label="URL" value={asset.url} />
            <Info label="Asset Type" value={asset.asset_type} />
            <Info label="Data Sensitivity" value={asset.data_sensitivity} />
            <Info label="Confidentiality Horizon" value={asset.confidentiality_horizon} />
            <Info label="Business Criticality" value={asset.business_criticality} />
            <Info label="Internet Exposure" value={asset.internet_exposure} />
            <Info label="Crypto Agility" value={asset.crypto_agility_readiness} />
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Scan UI</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-wrap gap-3">
            <Button type="button" onClick={() => runScan(asset.id, "openssl")} disabled={busy}>
              <Play className="h-4 w-4" aria-hidden="true" />
              Run Live OpenSSL Scan
            </Button>
            <Button type="button" variant="secondary" onClick={() => runScan(asset.id, "demo")} disabled={busy}>
              Run Demo Scan
            </Button>
          </div>
          {scanStage !== "idle" && <ScanProgress stage={scanStage} />}
          {scan?.scan_status === "failed" && (
            <p className="mt-4 rounded-md border border-red-400/40 bg-red-950/30 p-3 text-sm text-red-100">
              {scan.error_message}
            </p>
          )}
        </CardContent>
      </Card>
      <div className="grid gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>TLS Posture</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <TlsPosture normalized={normalized} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Quantum Risk</CardTitle>
          </CardHeader>
          <CardContent>
            {risk ? <RiskDimensions risk={risk} /> : <Empty text="Risk appears after asset metadata is available." />}
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Evidence And Recommendations</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {findings.map((finding) => (
            <FindingSnippet key={finding.id} finding={finding} asset={asset} />
          ))}
          {findings.length === 0 && <Empty text="No evidence-backed findings for this asset yet." />}
        </CardContent>
      </Card>
    </div>
  );
}

export function OrgForm({
  orgForm,
  setOrgForm,
  createOrg,
  busy,
}: {
  orgForm: OrganizationPayload;
  setOrgForm: (value: OrganizationPayload) => void;
  createOrg: (event: FormEvent<HTMLFormElement>) => void;
  busy: boolean;
}) {
  return (
    <form className="space-y-4" onSubmit={createOrg}>
      <Field label="Organization name">
        <input
          className={inputClass}
          value={orgForm.name}
          onChange={(event) => setOrgForm({ ...orgForm, name: event.target.value })}
          required
        />
      </Field>
      <Field label="Organization type">
        <select
          className={inputClass}
          value={orgForm.organization_type}
          onChange={(event) => setOrgForm({ ...orgForm, organization_type: event.target.value })}
        >
          {orgTypes.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
      </Field>
      <Field label="Industry">
        <input
          className={inputClass}
          value={orgForm.industry}
          onChange={(event) => setOrgForm({ ...orgForm, industry: event.target.value })}
          required
        />
      </Field>
      <Button type="submit" disabled={busy} className="w-full">
        <Building2 className="h-4 w-4" aria-hidden="true" />
        Create organization
      </Button>
    </form>
  );
}

export function AssetFormView({
  assetForm,
  setAssetForm,
  createAsset,
  busy,
}: {
  assetForm: AssetPayload;
  setAssetForm: (value: AssetPayload) => void;
  createAsset: (event: FormEvent<HTMLFormElement>) => void;
  busy: boolean;
}) {
  return (
    <form className="grid gap-4 md:grid-cols-2" onSubmit={createAsset}>
      <Field label="Asset name">
        <input
          className={inputClass}
          value={assetForm.asset_name}
          onChange={(event) => setAssetForm({ ...assetForm, asset_name: event.target.value })}
          required
        />
      </Field>
      <Field label="Hostname">
        <input
          className={inputClass}
          value={assetForm.hostname}
          onChange={(event) => setAssetForm({ ...assetForm, hostname: event.target.value })}
          required
        />
      </Field>
      <Field label="URL">
        <input
          type="url"
          className={inputClass}
          value={assetForm.url}
          onChange={(event) => setAssetForm({ ...assetForm, url: event.target.value })}
          required
        />
      </Field>
      <SelectField
        label="Asset type"
        value={assetForm.asset_type}
        options={assetTypes}
        onChange={(value) => setAssetForm({ ...assetForm, asset_type: value })}
      />
      <SelectField
        label="Data sensitivity"
        value={assetForm.data_sensitivity}
        options={sensitivities}
        onChange={(value) => setAssetForm({ ...assetForm, data_sensitivity: value })}
      />
      <SelectField
        label="Confidentiality horizon"
        value={assetForm.confidentiality_horizon}
        options={horizons}
        onChange={(value) => setAssetForm({ ...assetForm, confidentiality_horizon: value })}
      />
      <SelectField
        label="Business criticality"
        value={assetForm.business_criticality}
        options={criticalities}
        onChange={(value) => setAssetForm({ ...assetForm, business_criticality: value })}
      />
      <SelectField
        label="Internet exposure"
        value={assetForm.internet_exposure}
        options={exposures}
        onChange={(value) => setAssetForm({ ...assetForm, internet_exposure: value })}
      />
      <SelectField
        label="Crypto agility"
        value={assetForm.crypto_agility_readiness}
        options={agilities}
        onChange={(value) => setAssetForm({ ...assetForm, crypto_agility_readiness: value })}
      />
      <div className="md:col-span-2">
        <Button type="submit" disabled={busy} className="w-full">
          <Plus className="h-4 w-4" aria-hidden="true" />
          Add asset
        </Button>
      </div>
    </form>
  );
}

export function TlsPosture({ normalized }: { normalized: NormalizedOutput | null }) {
  const cert = normalized?.certificate;
  return (
    <>
      <Info label="TLS Versions" value={normalized?.observed_tls_versions?.join(", ") ?? "Not observed"} />
      <Info label="Negotiated TLS" value={normalized?.negotiated_tls_version ?? "Not observed"} />
      <Info label="Cipher" value={normalized?.cipher_suite ?? "Not observed"} />
      <Info
        label="Forward Secrecy"
        value={
          normalized?.forward_secrecy === undefined || normalized?.forward_secrecy === null
            ? "Not observed"
            : normalized.forward_secrecy
              ? "Observed"
              : "Not observed"
        }
      />
      <Info label="Certificate" value={cert?.subject ?? "Not observed"} />
      <Info label="Issuer" value={cert?.issuer ?? "Not observed"} />
      <Info
        label="Public Key"
        value={
          cert?.public_key_algorithm ? `${cert.public_key_algorithm} ${cert.public_key_size ?? ""}` : "Not observed"
        }
      />
      <Info label="Signature Algorithm" value={cert?.signature_algorithm ?? "Not observed"} />
    </>
  );
}

export function ScanProgress({ stage }: { stage: ScanStage }) {
  return (
    <div className="mt-4 grid gap-2 md:grid-cols-3">
      {stages.map((item, index) => {
        const active = stages.findIndex((candidate) => candidate.id === stage);
        const done = index <= active;
        return (
          <div
            key={item.id}
            className={`flex items-center gap-2 rounded-md border px-3 py-2 text-sm ${done ? "border-cyan-300/40 bg-cyan-400/10 text-cyan-100" : "border-border bg-card text-muted-foreground"}`}
          >
            <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
            {item.label}
          </div>
        );
      })}
    </div>
  );
}
