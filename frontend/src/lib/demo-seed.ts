import { api, Asset, AssetPayload, Organization } from "@/lib/api";

export async function seedDemoOrganization(): Promise<Organization> {
  const demoOrg = await api.createOrganization({
    name: "Q-Ready Demo Fintech",
    organization_type: "Fintech",
    industry: "Digital Payments",
  });
  const demoAssets: AssetPayload[] = [
    {
      hostname: "legacy-api.demo.q-ready.local",
      url: "https://legacy-api.demo.q-ready.local",
      asset_name: "Legacy Payments API",
      asset_type: "Payment Gateway",
      data_sensitivity: "Highly Confidential",
      confidentiality_horizon: "5+ years",
      business_criticality: "Critical",
      internet_exposure: "Public",
      crypto_agility_readiness: "Unknown",
      status: "Active",
    },
    {
      hostname: "partner-api.demo.q-ready.local",
      url: "https://partner-api.demo.q-ready.local",
      asset_name: "Partner Settlement API",
      asset_type: "Partner API",
      data_sensitivity: "Confidential",
      confidentiality_horizon: "1\u20135 years",
      business_criticality: "High",
      internet_exposure: "Partner",
      crypto_agility_readiness: "Medium",
      status: "Active",
    },
    {
      hostname: "modern.demo.q-ready.local",
      url: "https://modern.demo.q-ready.local",
      asset_name: "Modern Customer Portal",
      asset_type: "Customer Portal",
      data_sensitivity: "Confidential",
      confidentiality_horizon: "1\u20135 years",
      business_criticality: "High",
      internet_exposure: "Public",
      crypto_agility_readiness: "High",
      status: "Active",
    },
    {
      hostname: "pq-gateway.demo.q-ready.local",
      url: "https://pq-gateway.demo.q-ready.local",
      asset_name: "Quantum-Safe Payments Gateway",
      asset_type: "Payment Gateway",
      data_sensitivity: "Highly Confidential",
      confidentiality_horizon: "5+ years",
      business_criticality: "Critical",
      internet_exposure: "Public",
      crypto_agility_readiness: "High",
      status: "Active",
    },
  ];
  const created = [] as Asset[];
  for (const payload of demoAssets) created.push(await api.createAsset(demoOrg.id, payload));
  for (const item of created) await api.runScan(item.id, "demo");
  const [legacyApi, partnerApi, modernPortal, pqGateway] = created;
  const vendorBase = { cbom_provided: false, crypto_agility_clause: false, contract_renewal_year: null, notes: null };
  const edge = await api.createVendor(demoOrg.id, {
    ...vendorBase,
    name: "EdgeShield CDN",
    category: "CDN / WAF",
    service_endpoint: "pq-edge.demo.q-ready.local",
    data_access: "Customer personal data",
    criticality: "High",
    supported_asset_ids: [modernPortal.id, pqGateway.id],
    pq_roadmap: "Published",
    pq_target_year: 2026,
    hybrid_tls_support: "Yes",
    pq_signature_support: "Planned",
    cbom_provided: true,
    crypto_agility_clause: true,
  });
  const gateway = await api.createVendor(demoOrg.id, {
    ...vendorBase,
    name: "SwiftPay Gateway",
    category: "Payment gateway",
    service_endpoint: "partner-gw.demo.q-ready.local",
    data_access: "Payment data",
    criticality: "Critical",
    supported_asset_ids: [legacyApi.id, partnerApi.id],
    pq_roadmap: "Shared privately",
    pq_target_year: 2028,
    hybrid_tls_support: "Yes",
    pq_signature_support: "Unknown",
    contract_renewal_year: 2027,
  });
  await api.createVendor(demoOrg.id, {
    ...vendorBase,
    name: "CoreLedger Banking Suite",
    category: "Core banking",
    service_endpoint: null,
    data_access: "Payment data",
    criticality: "Critical",
    supported_asset_ids: [legacyApi.id],
    pq_roadmap: "Published",
    pq_target_year: 2031,
    hybrid_tls_support: "Planned",
    pq_signature_support: "Planned",
  });
  for (const vendor of [edge, gateway]) await api.scanVendor(vendor.id, "demo");
  return demoOrg;
}
