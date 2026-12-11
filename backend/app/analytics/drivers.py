"""Driver / contribution analysis across categorical dimensions."""

from __future__ import annotations

import pandas as pd

from app.models import DriverContribution


def compute_top_drivers(
    df: pd.DataFrame,
    date_col: str,
    metric: str,
    dimensions: list[str],
    prev_period: pd.Period,
    curr_period: pd.Period,
    freq: str,
    total_delta: float,
    limit: int = 3,
) -> list[DriverContribution]:
    """Identify which dimension values contributed most to a period-over-period delta."""
    if not dimensions or abs(total_delta) < 1e-9:
        return []

    period_series = df[date_col].dt.to_period(freq)
    prev_df = df[period_series == prev_period]
    curr_df = df[period_series == curr_period]

    candidates: list[DriverContribution] = []
    for dim in dimensions:
        if dim not in df.columns:
            continue
        prev_grp = prev_df.groupby(dim, dropna=False)[metric].sum()
        curr_grp = curr_df.groupby(dim, dropna=False)[metric].sum()
        all_keys = set(prev_grp.index).union(set(curr_grp.index))

        for key in all_keys:
            prev_val = float(prev_grp.get(key, 0.0))
            curr_val = float(curr_grp.get(key, 0.0))
            delta = curr_val - prev_val
            if abs(delta) < 1e-9:
                continue
            # Only include drivers moving in the same direction as the overall change
            if (total_delta < 0 and delta >= 0) or (total_delta > 0 and delta <= 0):
                continue
            contribution_pct = round((delta / total_delta) * 100.0, 1)
            candidates.append(
                DriverContribution(
                    dimension=dim,
                    value=str(key),
                    previous_value=round(prev_val, 2),
                    current_value=round(curr_val, 2),
                    delta=round(delta, 2),
                    contribution_pct=contribution_pct,
                )
            )

    candidates.sort(key=lambda d: abs(d.delta), reverse=True)
    return candidates[:limit]
