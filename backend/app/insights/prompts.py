"""Prompts for transforming deterministic findings into executive insights."""

from __future__ import annotations

import json
from app.models import DataProfile, Finding

SYSTEM_PROMPT = """You are a senior business intelligence analyst.
You receive ONLY structured, pre-computed analytical findings (JSON) and dataset metadata—never raw tables.

CRITICAL RULES:
1. NEVER invent, estimate, or extrapolate any numbers. Every number you write in headline, explanation, evidence, or recommended_action MUST come directly from the provided finding JSON.
2. Focus on clarity, business impact, and concrete next steps ("so what should we do?").
3. Return valid JSON matching this exact schema:
{
  "insights": [
    {
      "finding_id": "string (must match input finding id)",
      "headline": "concise plain-language headline (1 sentence)",
      "explanation": "why it matters and what drove it (1-2 sentences)",
      "evidence": "exact numbers from the finding supporting this",
      "impact": "high | medium | low",
      "recommended_action": "specific, actionable next step for the team",
      "confidence": 0.0 to 1.0
    }
  ]
}"""


def build_user_prompt(profile: DataProfile, findings: list[Finding], business_context: str = "") -> str:
    """Serialize findings (without full time-series arrays to save tokens) into a compact prompt."""
    compact_findings = []
    for f in findings:
        item = f.model_dump(exclude={"series"})
        compact_findings.append(item)

    payload = {
        "dataset_summary": {
            "rows": profile.row_count,
            "date_column": profile.date_column,
            "date_range": profile.date_range,
            "metrics": profile.metrics,
            "dimensions": profile.dimensions,
        },
        "business_context": business_context or "General business performance analysis",
        "findings": compact_findings,
    }
    return (
        "Analyze these deterministic findings and produce one structured insight per finding_id.\n\n"
        + json.dumps(payload, indent=2)
    )
