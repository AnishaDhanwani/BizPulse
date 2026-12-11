"""Generate plain-language insights via OpenAI API with deterministic fallback."""

from __future__ import annotations

import json
import os
from typing import Literal

from openai import OpenAI

from app.insights.prompts import SYSTEM_PROMPT, build_user_prompt
from app.models import DataProfile, Finding, Insight
from app.validation.verifier import verify_insight_numbers


def _determine_impact(finding: Finding) -> Literal["high", "medium", "low"]:
    pct = abs(finding.change_pct or 0.0)
    if finding.significance >= 0.8 or pct >= 15.0:
        return "high"
    if finding.significance >= 0.55 or pct >= 7.0:
        return "medium"
    return "low"


def _fallback_insight_for_finding(finding: Finding) -> Insight:
    """Deterministic template-based narrator when OpenAI API key is unavailable."""
    impact = _determine_impact(finding)
    metric_label = finding.metric.replace("_", " ")

    if finding.kind == "period_change":
        direction = "grew" if (finding.change_pct or 0) >= 0 else "dropped"
        pct = abs(finding.change_pct or 0.0)
        freq_label = finding.metadata.get("freq_label", "period-over-period")
        driver_clause = ""
        action = f"Review {metric_label} performance for {finding.period} and monitor next period."

        if finding.top_drivers:
            d0 = finding.top_drivers[0]
            driver_clause = (
                f", driven primarily by {d0.dimension} '{d0.value}' "
                f"({d0.contribution_pct:.1f}% of the change)"
            )
            if (finding.change_pct or 0) < 0:
                action = (
                    f"Investigate {d0.dimension} '{d0.value}' where {metric_label} moved from "
                    f"{d0.previous_value:,.2f} to {d0.current_value:,.2f}, and audit recent changes."
                )
            else:
                action = (
                    f"Double down on {d0.dimension} '{d0.value}' where {metric_label} rose from "
                    f"{d0.previous_value:,.2f} to {d0.current_value:,.2f}."
                )

        headline = f"{metric_label.capitalize()} {direction} {pct:.1f}% {freq_label}{driver_clause}."
        explanation = (
            f"Between {finding.period}, {metric_label} moved from "
            f"{finding.previous_value:,.2f} to {finding.current_value:,.2f} "
            f"(net change {finding.change_abs:+,.2f})."
        )
        evidence = finding.summary_fact

    elif finding.kind == "anomaly":
        direction = "spike" if (finding.change_pct or 0) >= 0 else "drop"
        headline = f"Unusual {direction} in {metric_label} during {finding.period} ({finding.change_pct:+.1f}% vs baseline)."
        explanation = (
            f"{metric_label.capitalize()} reached {finding.current_value:,.2f} compared to a "
            f"historical baseline of {finding.previous_value:,.2f} (z-score {finding.metadata.get('z_score', 0)})."
        )
        evidence = finding.summary_fact
        action = f"Audit operational events or data quality for {metric_label} in {finding.period}."

    elif finding.kind == "trend":
        direction = "upward" if (finding.change_pct or 0) >= 0 else "downward"
        headline = f"{metric_label.capitalize()} shows a sustained {direction} trend ({finding.change_pct:+.1f}% over {finding.period})."
        explanation = (
            f"Across {finding.period}, {metric_label} shifted from "
            f"{finding.previous_value:,.2f} to {finding.current_value:,.2f} "
            f"(R²={finding.metadata.get('r_squared', 0)})."
        )
        evidence = finding.summary_fact
        action = (
            f"Forecast capacity and targets assuming this {direction} trajectory continues."
            if direction == "upward"
            else f"Identify structural causes behind the {direction} {metric_label} trajectory."
        )

    else:
        headline = finding.summary_fact
        explanation = f"Segment breakdown shows concentration in {metric_label}."
        evidence = finding.summary_fact
        action = f"Review segment allocation and diversification for {metric_label}."

    validation = verify_insight_numbers(
        texts=[headline, explanation, evidence, action],
        finding=finding,
    )
    return Insight(
        finding_id=finding.id,
        headline=headline,
        explanation=explanation,
        evidence=evidence,
        impact=impact,
        recommended_action=action,
        confidence=finding.significance,
        validation=validation,
        finding=finding,
    )


def generate_insights(
    profile: DataProfile,
    findings: list[Finding],
    business_context: str = "",
) -> tuple[list[Insight], Literal["openai", "deterministic_fallback"]]:
    """Generate validated insights using OpenAI API if configured, else deterministic fallback."""
    if not findings:
        return [], "deterministic_fallback"

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"

    if not api_key:
        return [_fallback_insight_for_finding(f) for f in findings], "deterministic_fallback"

    findings_by_id = {f.id: f for f in findings}
    try:
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            response_format={"type": "json_object"},
            temperature=0.2,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(profile, findings, business_context)},
            ],
        )
        raw_content = response.choices[0].message.content or "{}"
        parsed = json.loads(raw_content)
        raw_insights = parsed.get("insights", [])

        insights: list[Insight] = []
        seen_ids: set[str] = set()
        for item in raw_insights:
            fid = item.get("finding_id")
            if fid not in findings_by_id or fid in seen_ids:
                continue
            seen_ids.add(fid)
            finding = findings_by_id[fid]
            headline = str(item.get("headline", "")).strip() or finding.summary_fact
            explanation = str(item.get("explanation", "")).strip()
            evidence = str(item.get("evidence", "")).strip() or finding.summary_fact
            action = str(item.get("recommended_action", "")).strip()
            impact = item.get("impact", _determine_impact(finding))
            if impact not in ("high", "medium", "low"):
                impact = _determine_impact(finding)
            confidence = float(item.get("confidence", finding.significance))
            confidence = max(0.0, min(1.0, round(confidence, 2)))

            validation = verify_insight_numbers(
                texts=[headline, explanation, evidence, action],
                finding=finding,
            )
            insights.append(
                Insight(
                    finding_id=fid,
                    headline=headline,
                    explanation=explanation,
                    evidence=evidence,
                    impact=impact,
                    recommended_action=action,
                    confidence=confidence,
                    validation=validation,
                    finding=finding,
                )
            )

        # Fill in any findings missed by the LLM
        for f in findings:
            if f.id not in seen_ids:
                insights.append(_fallback_insight_for_finding(f))

        return insights, "openai"
    except Exception:
        # Graceful fallback if OpenAI call fails (e.g. invalid key, rate limit, offline)
        return [_fallback_insight_for_finding(f) for f in findings], "deterministic_fallback"
