from abc import ABC, abstractmethod
from typing import Any


class ReportNarrativeGenerator(ABC):
    name = "base"

    @abstractmethod
    def executive_summary(self, facts: dict[str, Any]) -> str:
        raise NotImplementedError


class DeterministicReportNarrativeGenerator(ReportNarrativeGenerator):
    name = "deterministic"

    def executive_summary(self, facts: dict[str, Any]) -> str:
        organization = facts["organization"]
        score = facts["overall_score"]
        risk_label = facts["risk_label"]
        asset_count = facts["asset_count"]
        critical = facts["critical_findings"]
        high = facts["high_findings"]
        hndl = facts["hndl_exposed_assets"]
        return (
            f"{organization} has an overall Q-Ready quantum risk score of {score} ({risk_label}) across "
            f"{asset_count} assessed public asset(s). The assessment identified {critical} critical and {high} high "
            f"finding(s), with {hndl} asset(s) showing elevated Harvest-Now-Decrypt-Later exposure. The roadmap below "
            "prioritizes immediate remediation of currently deprecated cryptography while separating future quantum migration "
            "exposure from present-day cryptographic weakness."
        )


class LLMReportNarrativeGenerator(ReportNarrativeGenerator):
    name = "llm"

    def __init__(self, api_key: str | None):
        self.api_key = api_key

    def executive_summary(self, facts: dict[str, Any]) -> str:
        # Optional integration point. The assessment remains fully functional without an LLM,
        # and the LLM is only allowed to reword structured facts supplied by Q-Ready.
        if not self.api_key:
            return DeterministicReportNarrativeGenerator().executive_summary(facts)
        try:
            from openai import OpenAI  # type: ignore
        except Exception:
            return DeterministicReportNarrativeGenerator().executive_summary(facts)

        client = OpenAI(api_key=self.api_key)
        prompt = (
            "Write a concise executive summary for a cybersecurity consulting report. "
            "Use only these structured facts. Do not create findings, evidence, scores, or recommendations. "
            f"Facts: {facts}"
        )
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=prompt,
            max_output_tokens=220,
        )
        return response.output_text.strip() or DeterministicReportNarrativeGenerator().executive_summary(facts)


def narrative_generator_for(api_key: str | None) -> ReportNarrativeGenerator:
    if api_key:
        try:
            import openai  # noqa: F401
        except Exception:
            return DeterministicReportNarrativeGenerator()
        return LLMReportNarrativeGenerator(api_key)
    return DeterministicReportNarrativeGenerator()
