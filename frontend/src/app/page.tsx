"use client";

import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw } from "lucide-react";

import {
  api,
  Asset,
  AssetPayload,
  Finding,
  Organization,
  OrganizationGovernance,
  OrganizationPayload,
  OrganizationRisk,
  OrganizationRoadmap,
  Report,
  RiskScore,
  ScanResult,
} from "@/lib/api";
import { Button } from "@/components/ui/button";
import { View, ScanStage, stages, emptyOrg, emptyAsset } from "@/lib/options";
import { inputClass, EmptyWorkspace, Loading, Status } from "@/components/common";
import { MenuButton, Sidebar } from "@/components/app-shell";
import { Landing } from "@/components/landing";
import { Overview } from "@/components/views/overview";
import { AssetsView, FirstOrganization } from "@/components/views/assets";
import { FindingsView } from "@/components/views/findings";
import { RiskView } from "@/components/views/risk";
import { RoadmapView } from "@/components/views/roadmap";
import { GovernanceView } from "@/components/views/governance";
import { ReportsView } from "@/components/views/reports";
import { SettingsView } from "@/components/views/settings";
import { seedDemoOrganization } from "@/lib/demo-seed";
import { PqcPaymentDemo } from "@/components/pqc-payment-demo";
import { VendorReadiness } from "@/components/vendor-readiness";

export default function Home() {
  const [view, setView] = useState<View>("overview");
  const [menuOpen, setMenuOpen] = useState(false);
  const closeMenu = useCallback(() => setMenuOpen(false), []);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [orgId, setOrgId] = useState<number | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [assetId, setAssetId] = useState<number | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [risks, setRisks] = useState<Record<number, RiskScore>>({});
  const [orgRisk, setOrgRisk] = useState<OrganizationRisk | null>(null);
  const [roadmap, setRoadmap] = useState<OrganizationRoadmap | null>(null);
  const [governance, setGovernance] = useState<OrganizationGovernance | null>(null);
  const [reports, setReports] = useState<Report[]>([]);
  const [scans, setScans] = useState<Record<number, ScanResult>>({});
  const [orgForm, setOrgForm] = useState<OrganizationPayload>(emptyOrg);
  const [assetForm, setAssetForm] = useState<AssetPayload>(emptyAsset);
  const [severity, setSeverity] = useState("All");
  const [category, setCategory] = useState("All");
  const [assetFilter, setAssetFilter] = useState("All");
  const [quantum, setQuantum] = useState("All");
  const [roadmapAsset, setRoadmapAsset] = useState("All");
  const [roadmapPriority, setRoadmapPriority] = useState("All");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [scanStage, setScanStage] = useState<ScanStage>("idle");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const org = useMemo(() => orgs.find((item) => item.id === orgId) ?? null, [orgs, orgId]);
  const asset = useMemo(() => assets.find((item) => item.id === assetId) ?? assets[0] ?? null, [assets, assetId]);
  const filtered = findings.filter((finding) => {
    const owningAsset = assets.find((item) => item.id === finding.asset_id);
    return (
      (severity === "All" || finding.severity === severity) &&
      (category === "All" || finding.category === category) &&
      (assetFilter === "All" || owningAsset?.asset_name === assetFilter) &&
      (quantum === "All" || finding.quantum_relevance === quantum)
    );
  });
  const filteredRoadmap = (roadmap?.items ?? []).filter(
    (item) =>
      (roadmapAsset === "All" || item.asset === roadmapAsset) &&
      (roadmapPriority === "All" || item.priority === roadmapPriority),
  );
  const critical = findings.filter((item) => item.severity === "Critical").length;
  const high = findings.filter((item) => item.severity === "High").length;
  const hndl = Object.values(risks).filter((risk) => ["High", "Critical"].includes(risk.hndl.level)).length;
  const latest = Object.values(scans).sort(
    (a, b) => new Date(b.started_at).getTime() - new Date(a.started_at).getTime(),
  )[0];

  async function refresh(preferredOrgId?: number) {
    setError("");
    setLoading(true);
    try {
      const orgList = await api.listOrganizations();
      setOrgs(orgList);
      const wanted = preferredOrgId ?? orgId;
      const nextOrgId = orgList.some((item) => item.id === wanted) ? wanted : (orgList[0]?.id ?? null);
      setOrgId(nextOrgId);
      if (!nextOrgId) {
        setAssets([]);
        setFindings([]);
        setRisks({});
        setOrgRisk(null);
        setRoadmap(null);
        setGovernance(null);
        setReports([]);
        setScans({});
        return;
      }
      const [assetList, orgFindings] = await Promise.all([
        api.listAssets(nextOrgId),
        api.getOrganizationFindings(nextOrgId),
      ]);
      setAssets(assetList);
      setFindings(orgFindings);
      setAssetId((current) =>
        current && assetList.some((item) => item.id === current) ? current : (assetList[0]?.id ?? null),
      );
      const riskSettled = await Promise.allSettled(assetList.map((item) => api.getAssetRisk(item.id)));
      const nextRisks: Record<number, RiskScore> = {};
      riskSettled.forEach((result) => {
        if (result.status === "fulfilled") nextRisks[result.value.asset_id] = result.value;
      });
      setRisks(nextRisks);
      const scanSettled = await Promise.allSettled(assetList.map((item) => api.getScanStatus(item.id)));
      const nextScans: Record<number, ScanResult> = {};
      scanSettled.forEach((result) => {
        if (result.status === "fulfilled") nextScans[result.value.asset_id] = result.value;
      });
      setScans(nextScans);
      const [nextOrgRisk, nextRoadmap, nextGovernance, nextReports] = await Promise.all([
        api.getOrganizationRisk(nextOrgId),
        api.getOrganizationRoadmap(nextOrgId),
        api.getOrganizationGovernance(nextOrgId),
        api.listOrganizationReports(nextOrgId),
      ]);
      setOrgRisk(nextOrgRisk);
      setRoadmap(nextRoadmap);
      setGovernance(nextGovernance);
      setReports(nextReports);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Unable to load Q-Ready data");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    refresh();
  }, []);

  async function createOrg(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const created = await api.createOrganization(orgForm);
      setOrgForm(emptyOrg);
      setMessage("Organization created.");
      setView("assets");
      await refresh(created.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Organization could not be created");
    } finally {
      setBusy(false);
    }
  }
  async function createAsset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!orgId) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const created = await api.createAsset(orgId, assetForm);
      setAssetForm(emptyAsset);
      setAssetId(created.id);
      setMessage("Asset added. Run a scan to collect TLS evidence.");
      await refresh(orgId);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Asset could not be created");
    } finally {
      setBusy(false);
    }
  }
  async function runScan(id: number, scanner: "demo" | "openssl" = "demo") {
    setBusy(true);
    setError("");
    setMessage("");
    let index = 0;
    setScanStage(stages[index].id);
    const timer = window.setInterval(() => {
      index = Math.min(index + 1, stages.length - 1);
      setScanStage(stages[index].id);
    }, 550);
    try {
      const scan = await api.runScan(id, scanner);
      setScans((current) => ({ ...current, [id]: scan }));
      scan.scan_status === "failed"
        ? setError(scan.error_message ?? "Scan failed. No findings were fabricated.")
        : setMessage(`${scanner === "openssl" ? "Live OpenSSL" : "Demo"} scan completed and findings normalized.`);
      await refresh(orgId ?? undefined);
      setView("assets");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Scan request failed");
    } finally {
      window.clearInterval(timer);
      setScanStage("idle");
      setBusy(false);
    }
  }
  async function exploreDemo() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const demoOrg = await seedDemoOrganization();
      setMessage("Demo assessment created using real backend APIs and deterministic scanner results.");
      setView("overview");
      await refresh(demoOrg.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Demo setup failed");
    } finally {
      setBusy(false);
    }
  }

  async function generateReport() {
    if (!orgId) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const report = await api.generateOrganizationReport(orgId);
      setReports((current) => [report, ...current.filter((item) => item.id !== report.id)]);
      setMessage("Report generated from scanner-backed evidence and deterministic risk data.");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Report could not be generated");
    } finally {
      setBusy(false);
    }
  }

  async function deleteOrganization() {
    if (!org) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api.deleteOrganization(org.id);
      setScans({});
      setView("overview");
      setMessage(`Deleted ${org.name} and all of its assessment data.`);
      await refresh(orgs.find((item) => item.id !== org.id)?.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Organization could not be deleted");
    } finally {
      setBusy(false);
    }
  }

  function renderView() {
    if (view === "pqc") return <PqcPaymentDemo />;
    if (!org && view === "assets")
      return <FirstOrganization orgForm={orgForm} setOrgForm={setOrgForm} createOrg={createOrg} busy={busy} />;
    if (!org) return <EmptyWorkspace onStart={() => setView("assets")} />;
    if (view === "overview")
      return (
        <Overview
          organization={org}
          orgRisk={orgRisk}
          assets={assets}
          critical={critical}
          high={high}
          hndl={hndl}
          latest={latest}
          risks={risks}
          findings={findings}
        />
      );
    if (view === "assets")
      return (
        <AssetsView
          assets={assets}
          selected={asset}
          risk={asset ? risks[asset.id] : undefined}
          scan={asset ? scans[asset.id] : undefined}
          findings={asset ? findings.filter((item) => item.asset_id === asset.id) : []}
          orgForm={orgForm}
          assetForm={assetForm}
          setOrgForm={setOrgForm}
          setAssetForm={setAssetForm}
          createOrg={createOrg}
          createAsset={createAsset}
          selectAsset={setAssetId}
          runScan={runScan}
          busy={busy}
          scanStage={scanStage}
        />
      );
    if (view === "findings")
      return (
        <FindingsView
          findings={filtered}
          allFindings={findings}
          assets={assets}
          filters={{ severity, category, assetFilter, quantum }}
          setters={{ setSeverity, setCategory, setAssetFilter, setQuantum }}
        />
      );
    if (view === "risk") return <RiskView orgRisk={orgRisk} risks={risks} assets={assets} />;
    if (view === "roadmap")
      return (
        <RoadmapView
          items={filteredRoadmap}
          allItems={roadmap?.items ?? []}
          assets={assets}
          filters={{ asset: roadmapAsset, priority: roadmapPriority }}
          setters={{ setAsset: setRoadmapAsset, setPriority: setRoadmapPriority }}
        />
      );
    if (view === "governance") return <GovernanceView governance={governance} />;
    if (view === "vendors") return <VendorReadiness key={org.id} orgId={org.id} assets={assets} />;
    if (view === "reports")
      return (
        <ReportsView
          reports={reports}
          generateReport={generateReport}
          busy={busy}
          cbomUrl={orgId ? api.cbomUrl(orgId) : null}
        />
      );
    return (
      <SettingsView
        key={org.id}
        organization={org}
        assetCount={assets.length}
        deleteOrganization={deleteOrganization}
        busy={busy}
      />
    );
  }

  return (
    <main className="min-h-screen bg-background text-foreground">
      <div className="flex min-h-screen">
        <Sidebar view={view} onSelect={setView} mobileOpen={menuOpen} onClose={closeMenu} />
        <section className="flex min-w-0 flex-1 flex-col">
          <header className="border-b border-border bg-[#081322] px-5 py-4 md:px-8">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="flex items-center gap-3">
                <MenuButton onClick={() => setMenuOpen(true)} />
                <div>
                  <p className="text-sm text-muted-foreground">Public cryptographic footprint</p>
                  <h1 className="text-2xl font-semibold tracking-normal">Q-Ready Quantum Readiness Console</h1>
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-3">
                <select
                  className={inputClass + " min-w-0 flex-1 sm:min-w-64"}
                  value={orgId ?? ""}
                  onChange={(event) => refresh(Number(event.target.value))}
                >
                  <option value="" disabled>
                    Select organization
                  </option>
                  {orgs.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => refresh(orgId ?? undefined)}
                  disabled={loading}
                >
                  <RefreshCw className="h-4 w-4" aria-hidden="true" />
                  Refresh
                </Button>
              </div>
            </div>
          </header>
          <div className="mx-auto w-full max-w-7xl flex-1 px-5 py-6 md:px-8">
            {(message || error) && <Status message={message} error={error} />}
            <Landing onStart={() => setView("assets")} onDemo={exploreDemo} disabled={busy} />
            {loading ? <Loading /> : renderView()}
          </div>
        </section>
      </div>
    </main>
  );
}
