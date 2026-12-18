import { AssetPayload, OrganizationPayload } from "@/lib/api";

export type View =
  "overview" | "assets" | "findings" | "risk" | "roadmap" | "governance" | "vendors" | "pqc" | "reports" | "settings";

export type ScanStage = "idle" | "validating" | "tls" | "certificate" | "classifying" | "exposure" | "risk";

export const orgTypes = ["Bank", "NBFC", "Fintech", "IFSC Entity", "Other Financial Institution"];

export const assetTypes = ["Website", "API", "Customer Portal", "Payment Gateway", "Partner API", "Other"];

export const sensitivities = ["Public", "Internal", "Confidential", "Highly Confidential"];

export const horizons = ["Less than 1 year", "1\u20135 years", "5+ years"];

export const criticalities = ["Low", "Medium", "High", "Critical"];

export const exposures = ["Public", "Restricted", "Partner", "Internal"];

export const agilities = ["High", "Medium", "Low", "Unknown"];

export const stages: { id: ScanStage; label: string }[] = [
  { id: "validating", label: "Validating target" },
  { id: "tls", label: "Collecting TLS information" },
  { id: "certificate", label: "Analyzing certificate" },
  { id: "classifying", label: "Classifying cryptography" },
  { id: "exposure", label: "Evaluating quantum exposure" },
  { id: "risk", label: "Calculating risk" },
];

export const emptyOrg: OrganizationPayload = { name: "", organization_type: "Fintech", industry: "" };

export const emptyAsset: AssetPayload = {
  hostname: "",
  url: "",
  asset_name: "",
  asset_type: "Website",
  data_sensitivity: "Confidential",
  confidentiality_horizon: "1\u20135 years",
  business_criticality: "High",
  internet_exposure: "Public",
  crypto_agility_readiness: "Unknown",
  status: "Active",
};
