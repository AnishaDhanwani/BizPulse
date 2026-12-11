"""Main deterministic analytics orchestrator."""

from __future__ import annotations

import pandas as pd

from app.analytics.anomalies import detect_anomalies
from app.analytics.trends import analyze_period_changes_and_trends
from app.models import DataProfile, DriverContribution, Finding


def _analyze_top_contributors_without_dates(
    df: pd.DataFrame,
    metrics: list[str],
    dimensions: list[str],
) -> list[Finding]:
    """Fallback analysis when no date column is present: top segment shares."""
    findings: list[Finding] = []
    if not dimensions:
        return findings

    for metric in metrics[:4]:
        total = float(df[metric].sum())
        if abs(total) < 1e-9:
            continue
        dim = dimensions[0]
        grp = df.groupby(dim)[metric].sum().sort_values(ascending=False)
        if grp.empty:
            continue
        top_key = str(grp.index[0])
        top_val = float(grp.iloc[0])
        share_pct = round((top_val / total) * 100.0, 1)
        drivers = [
            DriverContribution(
                dimension=dim,
                value=str(k),
                previous_value=0.0,
                current_value=round(float(v), 2),
                delta=round(float(v), 2),
                contribution_pct=round((float(v) / total) * 100.0, 1),
            )
            for k, v in grp.head(3).items()
        ]
        findings.append(
            Finding(
                id=f"top_{metric}_{dim}",
                kind="top_contributor",
                metric=metric,
                period="overall",
                current_value=round(top_val, 2),
                previous_value=round(total, 2),
                change_pct=share_pct,
                significance=0.7,
                summary_fact=(
                    f"In {metric} (total {total:,.2f}), {dim}={top_key} is the largest segment "
                    f"at {top_val:,.2f} ({share_pct}% of total)."
                ),
                top_drivers=drivers,
            )
        )
    return findings


def run_analytics(
    df: pd.DataFrame,
    profile: DataProfile,
    max_findings: int = 8,
    min_significance: float = 0.35,
) -> list[Finding]:
    """Run all deterministic analyzers and return ranked, capped findings."""
    if not profile.metrics:
        return []

    findings: list[Finding] = []
    if profile.date_column and profile.date_column in df.columns:
        findings.extend(
            analyze_period_changes_and_trends(
                df=df,
                date_col=profile.date_column,
                metrics=profile.metrics,
                dimensions=profile.dimensions,
            )
        )
        findings.extend(
            detect_anomalies(
                df=df,
                date_col=profile.date_column,
                metrics=profile.metrics,
            )
        )
    else:
        findings.extend(
            _analyze_top_contributors_without_dates(
                df=df,
                metrics=profile.metrics,
                dimensions=profile.dimensions,
            )
        )

    # Filter out low-significance noise and sort by significance * magnitude
    significant = [f for f in findings if f.significance >= min_significance]
    significant.sort(
        key=lambda f: (f.significance, abs(f.change_pct or 0.0)),
        reverse=True,
    )
    return significant[:max_findings]
