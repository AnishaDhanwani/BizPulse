"""Z-score anomaly detection on time-series metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.analytics.trends import choose_period_freq
from app.models import Finding, TimeSeriesPoint


def detect_anomalies(
    df: pd.DataFrame,
    date_col: str,
    metrics: list[str],
    z_threshold: float = 2.0,
) -> list[Finding]:
    """Detect statistically anomalous periods using robust z-score (MAD) and standard z-score."""
    findings: list[Finding] = []
    freq = choose_period_freq(df[date_col])
    df_p = df.copy()
    df_p["_period"] = df_p[date_col].dt.to_period(freq)

    for metric in metrics:
        agg = df_p.groupby("_period")[metric].sum().sort_index()
        if len(agg) < 5:
            continue

        values = agg.to_numpy(dtype=float)
        median = float(np.median(values))
        mad = float(np.median(np.abs(values - median)))
        std = float(np.std(values))

        # Use modified z-score when MAD > 0, else fall back to standard z-score
        if mad > 1e-9:
            z_scores = 0.6745 * (values - median) / mad
        elif std > 1e-9:
            z_scores = (values - float(np.mean(values))) / std
        else:
            continue

        abs_z = np.abs(z_scores)
        max_idx = int(np.argmax(abs_z))
        max_z = float(abs_z[max_idx])

        if max_z >= z_threshold:
            anom_period = str(agg.index[max_idx])
            anom_val = float(values[max_idx])
            baseline = median if mad > 1e-9 else float(np.mean(values))
            diff_pct = ((anom_val - baseline) / abs(baseline)) * 100.0 if abs(baseline) > 1e-9 else 0.0
            kind_word = "spike" if anom_val > baseline else "drop"
            significance = round(min(0.99, max(0.5, 1.0 - np.exp(-0.5 * max_z))), 2)

            series_points = [
                TimeSeriesPoint(period=str(p), value=round(float(v), 2))
                for p, v in agg.items()
            ]
            findings.append(
                Finding(
                    id=f"anomaly_{metric}_{anom_period}",
                    kind="anomaly",
                    metric=metric,
                    period=anom_period,
                    current_value=round(anom_val, 2),
                    previous_value=round(baseline, 2),
                    change_abs=round(anom_val - baseline, 2),
                    change_pct=round(diff_pct, 2),
                    significance=significance,
                    summary_fact=(
                        f"Anomalous {kind_word} detected in {metric} during {anom_period}: "
                        f"{anom_val:,.2f} vs baseline {baseline:,.2f} ({diff_pct:+.1f}%, z={z_scores[max_idx]:+.2f})."
                    ),
                    series=series_points,
                    metadata={"z_score": round(float(z_scores[max_idx]), 2), "baseline": round(baseline, 2)},
                )
            )

    return findings
