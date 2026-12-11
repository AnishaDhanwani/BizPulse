"""Period-over-period comparison and linear trend detection."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from app.analytics.drivers import compute_top_drivers
from app.models import Finding, TimeSeriesPoint


def choose_period_freq(dates: pd.Series) -> str:
    """Choose 'W' (weekly), 'M' (monthly), or 'D' (daily) based on data span."""
    span_days = int((dates.max() - dates.min()).days)
    if span_days <= 21:
        return "D"
    if span_days <= 180:
        return "W"
    return "M"


def analyze_period_changes_and_trends(
    df: pd.DataFrame,
    date_col: str,
    metrics: list[str],
    dimensions: list[str],
) -> list[Finding]:
    """Compute period-over-period changes and multi-period linear trends for each metric."""
    findings: list[Finding] = []
    freq = choose_period_freq(df[date_col])
    freq_label = {"D": "day-over-day", "W": "week-over-week", "M": "month-over-month"}[freq]

    df_with_period = df.copy()
    df_with_period["_period"] = df_with_period[date_col].dt.to_period(freq)

    for metric in metrics:
        agg = (
            df_with_period.groupby("_period")[metric]
            .sum()
            .sort_index()
        )
        if len(agg) < 2:
            continue

        series_points = [
            TimeSeriesPoint(period=str(p), value=round(float(v), 2))
            for p, v in agg.items()
        ]

        # 1. Latest vs Previous period comparison
        prev_period = agg.index[-2]
        curr_period = agg.index[-1]
        prev_val = float(agg.iloc[-2])
        curr_val = float(agg.iloc[-1])
        change_abs = curr_val - prev_val
        change_pct = ((change_abs / abs(prev_val)) * 100.0) if abs(prev_val) > 1e-9 else 0.0

        # Significance based on magnitude of % change and historical volatility
        hist_std = float(agg.pct_change().dropna().std()) if len(agg) >= 4 else 0.05
        hist_std = max(hist_std, 0.02)
        z_equiv = abs(change_pct / 100.0) / hist_std
        significance = round(min(0.99, max(0.25, 1.0 - np.exp(-0.6 * z_equiv))), 2)

        if abs(change_pct) >= 3.0:
            top_drivers = compute_top_drivers(
                df=df,
                date_col=date_col,
                metric=metric,
                dimensions=dimensions,
                prev_period=prev_period,
                curr_period=curr_period,
                freq=freq,
                total_delta=change_abs,
                limit=3,
            )
            direction = "increased" if change_pct > 0 else "dropped"
            driver_note = ""
            if top_drivers:
                d0 = top_drivers[0]
                driver_note = (
                    f" Top driver: {d0.dimension}={d0.value} "
                    f"({d0.contribution_pct}% of the change, delta {d0.delta:+,.2f})."
                )
            findings.append(
                Finding(
                    id=f"period_{metric}",
                    kind="period_change",
                    metric=metric,
                    period=f"{curr_period} vs {prev_period}",
                    current_value=round(curr_val, 2),
                    previous_value=round(prev_val, 2),
                    change_abs=round(change_abs, 2),
                    change_pct=round(change_pct, 2),
                    significance=significance,
                    summary_fact=(
                        f"{metric} {direction} {abs(change_pct):.1f}% {freq_label} "
                        f"from {prev_val:,.2f} to {curr_val:,.2f} ({curr_period} vs {prev_period}).{driver_note}"
                    ),
                    top_drivers=top_drivers,
                    series=series_points,
                    metadata={"freq": freq, "freq_label": freq_label},
                )
            )

        # 2. Multi-period linear trend (if >= 4 periods)
        if len(agg) >= 4:
            x = np.arange(len(agg), dtype=float)
            y = agg.to_numpy(dtype=float)
            res = stats.linregress(x, y)
            if not np.isnan(res.pvalue) and res.pvalue < 0.15 and abs(res.rvalue) >= 0.55:
                mean_y = float(np.mean(y))
                total_trend_pct = ((res.slope * (len(agg) - 1)) / abs(mean_y)) * 100.0 if abs(mean_y) > 1e-9 else 0.0
                if abs(total_trend_pct) >= 5.0:
                    trend_dir = "upward" if res.slope > 0 else "downward"
                    trend_sig = round(min(0.99, max(0.4, 1.0 - float(res.pvalue))), 2)
                    findings.append(
                        Finding(
                            id=f"trend_{metric}",
                            kind="trend",
                            metric=metric,
                            period=f"{agg.index[0]} to {agg.index[-1]}",
                            current_value=round(curr_val, 2),
                            previous_value=round(float(agg.iloc[0]), 2),
                            change_abs=round(curr_val - float(agg.iloc[0]), 2),
                            change_pct=round(total_trend_pct, 2),
                            significance=trend_sig,
                            summary_fact=(
                                f"{metric} shows a sustained {trend_dir} trend across {len(agg)} periods "
                                f"({total_trend_pct:+.1f}% overall, R²={res.rvalue**2:.2f}, p={res.pvalue:.3f})."
                            ),
                            series=series_points,
                            metadata={"r_squared": round(float(res.rvalue**2), 3), "p_value": round(float(res.pvalue), 4)},
                        )
                    )

    return findings
