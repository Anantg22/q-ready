import { RiskScore } from "@/lib/api";

export function unique(values: string[]) {
  return Array.from(new Set(values.filter(Boolean))).sort();
}

export const zeroDimensions = {
  internet_exposure_score: 0,
  crypto_weakness_score: 0,
  confidentiality_horizon_score: 0,
  business_criticality_score: 0,
  crypto_agility_score: 0,
};

export function averageDimensions(scores: RiskScore[]) {
  const total = scores.length || 1;
  return {
    internet_exposure_score: sum(scores, "internet_exposure_score") / total,
    crypto_weakness_score: sum(scores, "crypto_weakness_score") / total,
    confidentiality_horizon_score: sum(scores, "confidentiality_horizon_score") / total,
    business_criticality_score: sum(scores, "business_criticality_score") / total,
    crypto_agility_score: sum(scores, "crypto_agility_score") / total,
  };
}

export function sum(scores: RiskScore[], key: keyof typeof zeroDimensions) {
  return scores.reduce((total, score) => total + score[key], 0);
}
