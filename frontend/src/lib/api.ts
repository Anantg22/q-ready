export const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export type Organization = {
  id: number;
  name: string;
  organization_type: string;
  industry: string;
  created_at?: string;
  updated_at?: string;
};

export type Asset = {
  id: number;
  organization_id: number;
  hostname: string;
  url: string;
  asset_name: string;
  asset_type: string;
  data_sensitivity: string;
  confidentiality_horizon: string;
  business_criticality: string;
  internet_exposure: string;
  crypto_agility_readiness: string;
  status: string;
  created_at?: string;
  updated_at?: string;
};

export type Finding = {
  id: number;
  asset_id: number;
  scan_result_id: number;
  category: string;
  title: string;
  description: string;
  severity: string;
  evidence: string;
  recommendation: string;
  quantum_relevance: string;
  created_at: string;
};

export type ScanResult = {
  id: number;
  asset_id: number;
  scanner: string;
  scan_status: string;
  started_at: string;
  completed_at: string | null;
  raw_output: Record<string, unknown> | null;
  normalized_output: NormalizedOutput | null;
  error_message: string | null;
};

export type NormalizedOutput = {
  target?: string;
  observed_tls_versions?: string[];
  negotiated_tls_version?: string | null;
  cipher_suite?: string | null;
  key_exchange?: string | null;
  forward_secrecy?: boolean | null;
  deprecated_crypto?: string[];
  key_exchange_group?: string | null;
  pq_key_exchange?: {
    status: "pq_hybrid_default" | "pq_supported_not_preferred" | "classical_only" | "unknown";
    default_group?: string | null;
    default_group_class?: string | null;
    pq_probe_group?: string | null;
    pq_probe_supported?: boolean | null;
    detail?: string;
  };
  certificate?: {
    subject?: string | null;
    issuer?: string | null;
    not_before?: string | null;
    not_after?: string | null;
    signature_algorithm?: string | null;
    public_key_algorithm?: string | null;
    public_key_size?: number | null;
  };
};

export type RiskScore = {
  id: number;
  asset_id: number;
  internet_exposure_score: number;
  crypto_weakness_score: number;
  confidentiality_horizon_score: number;
  business_criticality_score: number;
  crypto_agility_score: number;
  total_score: number;
  risk_label: string;
  rationale: string;
  created_at: string;
  crypto_classification: {
    modern_classical: string[];
    legacy_deprecated: string[];
    quantum_sensitive_public_key: string[];
    evidence: string[];
    summary: string;
    post_quantum_key_exchange?: string[];
    pq_key_exchange_status?: string;
  };
  hndl: {
    level: string;
    score: number;
    rationale: string;
    contributing_evidence: string[];
    recommended_action: string;
  };
  mosca?: MoscaAssessment | null;
  scan_evidence: "current" | "failed" | "not_scanned";
};

export type MoscaAssessment = {
  shelf_life_years: number;
  migration_years: number;
  threat_year: number;
  regulatory_target_year: number;
  start_by_year: number;
  complete_by_year: number;
  years_remaining: number;
  status: "Overdue" | "Start now" | "Plan now" | "On track";
  applies_to: "confidentiality" | "authentication";
  rationale: string;
};

export type VerificationResult = { ecdsa_p256: boolean; ml_dsa_65: boolean; accepted: boolean };

export type PaymentDemo = {
  message: Record<string, unknown>;
  canonical_size_bytes: number;
  signature: {
    scheme: string;
    ecdsa_p256_bytes: number;
    ml_dsa_65_bytes: number;
    ecdsa_p256_public_key_bytes: number;
    ml_dsa_65_public_key_bytes: number;
    verification: VerificationResult;
  };
  tamper_test: { altered_field: string; original: string; altered_to: string; verification: VerificationResult } | null;
  encryption: {
    scheme: string;
    x25519_ephemeral_public_bytes: number;
    ml_kem_768_ciphertext_bytes: number;
    encrypted_payload_bytes: number;
    recipient_decrypted_ok: boolean;
  };
  harvest_now_decrypt_later_simulation: {
    scenario: string;
    classical_only_channel_decrypted: boolean;
    hybrid_channel_decrypted: boolean;
  };
  disclaimer: string;
};

export type VendorPayload = {
  name: string;
  category: string;
  service_endpoint: string | null;
  data_access: string;
  criticality: string;
  supported_asset_ids: number[];
  pq_roadmap: string;
  pq_target_year: number | null;
  hybrid_tls_support: string;
  pq_signature_support: string;
  cbom_provided: boolean;
  crypto_agility_clause: boolean;
  contract_renewal_year: number | null;
  notes: string | null;
};

export type VendorAssessment = {
  score: number;
  status: "Blocking" | "At risk" | "On track" | "Ready";
  evidence_basis: string;
  scan_pq_status: string;
  required_by_year: number;
  required_by_source: string;
  deadline_gap_years: number | null;
  contradictions: string[];
  rationale: string[];
  actions: { priority: string; title: string; description: string }[];
};

export type Vendor = VendorPayload & {
  id: number;
  organization_id: number;
  scanner: string | null;
  scan_status: string | null;
  scan_error: string | null;
  scanned_at: string | null;
  key_exchange_group: string | null;
  assessment: VendorAssessment;
};

export type VendorPortfolio = {
  organization_id: number;
  vendor_count: number;
  status_counts: Record<string, number>;
  blocking_vendors: string[];
  vendors: Vendor[];
};

export type PqcBenchmark = {
  iterations: number;
  rows: {
    operation: string;
    classical_ms: number;
    hybrid_ms: number;
    overhead_ms: number;
    classical_bytes: number;
    hybrid_bytes: number;
  }[];
  per_payment_classical_ms: number;
  per_payment_hybrid_ms: number;
  hybrid_payments_per_second_per_core: number | null;
  note: string;
};

export type OrganizationRisk = {
  organization_id: number;
  total_score: number;
  risk_label: string;
  rationale: string;
  asset_count: number;
  asset_scores: RiskScore[];
};

export type Report = {
  id: number;
  organization_id: number;
  title: string;
  report_type: string;
  status: string;
  file_path: string;
  narrative_generator: string;
  summary: string;
  created_at: string;
  download_url: string;
};

export type RoadmapItem = {
  id: number;
  asset_id: number;
  priority: string;
  timeframe: string;
  asset: string;
  title: string;
  description: string;
  rationale: string;
  impact: string;
  effort: string;
  status: string;
  created_at: string;
};

export type OrganizationRoadmap = {
  organization_id: number;
  items: RoadmapItem[];
};

export type GovernanceMapping = {
  id: number;
  asset_id: number;
  asset: string;
  finding_id: number | null;
  governance_area: string;
  rbi_aligned_area: string;
  sebi_aligned_area: string;
  ifsca_aligned_area: string;
  mapping_type: string;
  rationale: string;
  evidence: string;
  disclaimer: string;
  created_at: string;
};

export type OrganizationGovernance = {
  organization_id: number;
  disclaimer: string;
  mappings: GovernanceMapping[];
};

export type OrganizationPayload = {
  name: string;
  organization_type: string;
  industry: string;
};

export type AssetPayload = Omit<Asset, "id" | "organization_id" | "created_at" | "updated_at">;

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : detail;
    } catch {
      // Keep the HTTP status message when the backend returns no JSON body.
    }
    throw new Error(detail);
  }

  return response.json() as Promise<T>;
}

export const api = {
  listOrganizations: () => request<Organization[]>("/api/organizations"),
  createOrganization: (payload: OrganizationPayload) =>
    request<Organization>("/api/organizations", { method: "POST", body: JSON.stringify(payload) }),
  listAssets: (organizationId: number) => request<Asset[]>(`/api/organizations/${organizationId}/assets`),
  createAsset: (organizationId: number, payload: AssetPayload) =>
    request<Asset>(`/api/organizations/${organizationId}/assets`, { method: "POST", body: JSON.stringify(payload) }),
  getAssetFindings: (assetId: number) => request<Finding[]>(`/api/assets/${assetId}/findings`),
  getOrganizationFindings: (organizationId: number) =>
    request<Finding[]>(`/api/organizations/${organizationId}/findings`),
  getAssetRisk: (assetId: number) => request<RiskScore>(`/api/assets/${assetId}/risk`),
  getOrganizationRisk: (organizationId: number) =>
    request<OrganizationRisk>(`/api/organizations/${organizationId}/risk`),
  getOrganizationRoadmap: (organizationId: number) =>
    request<OrganizationRoadmap>(`/api/organizations/${organizationId}/roadmap`),
  getOrganizationGovernance: (organizationId: number) =>
    request<OrganizationGovernance>(`/api/organizations/${organizationId}/governance`),
  listOrganizationReports: (organizationId: number) =>
    request<Report[]>(`/api/organizations/${organizationId}/reports`),
  generateOrganizationReport: (organizationId: number) =>
    request<Report>(`/api/organizations/${organizationId}/reports`, { method: "POST" }),
  getScanStatus: (assetId: number) => request<ScanResult>(`/api/assets/${assetId}/scan-status`),
  runPaymentDemo: (amount: string, tamperAmount: string | null) =>
    request<PaymentDemo>("/api/pqc/payment-demo", {
      method: "POST",
      body: JSON.stringify({ amount, tamper_amount: tamperAmount }),
    }),
  runPqcBenchmark: (iterations = 200) => request<PqcBenchmark>(`/api/pqc/benchmark?iterations=${iterations}`),
  cbomUrl: (organizationId: number) => `${apiBaseUrl}/api/organizations/${organizationId}/cbom`,
  listVendors: (organizationId: number) => request<VendorPortfolio>(`/api/organizations/${organizationId}/vendors`),
  createVendor: (organizationId: number, payload: VendorPayload) =>
    request<Vendor>(`/api/organizations/${organizationId}/vendors`, { method: "POST", body: JSON.stringify(payload) }),
  scanVendor: (vendorId: number, scanner: "demo" | "openssl") =>
    request<Vendor>(`/api/vendors/${vendorId}/scan`, { method: "POST", body: JSON.stringify({ scanner }) }),
  deleteOrganization: async (organizationId: number) => {
    const response = await fetch(`${apiBaseUrl}/api/organizations/${organizationId}`, { method: "DELETE" });
    if (!response.ok) throw new Error(`Delete failed with status ${response.status}`);
  },
  deleteVendor: async (vendorId: number) => {
    const response = await fetch(`${apiBaseUrl}/api/vendors/${vendorId}`, { method: "DELETE" });
    if (!response.ok) throw new Error(`Delete failed with status ${response.status}`);
  },
  runScan: (assetId: number, scanner: "demo" | "openssl" = "demo") =>
    request<ScanResult>(`/api/assets/${assetId}/scan`, { method: "POST", body: JSON.stringify({ scanner }) }),
};
