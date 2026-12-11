"""Central semantic metric definitions and deterministic BI dashboard calculations."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from app.analytics.trends import choose_period_freq
from app.models import (
    BiDashboardData,
    DataProfile,
    DimensionBreakdown,
    DimensionBreakdownItem,
    KpiMetric,
)

# Canonical semantic roles -> ordered alias candidates (normalized lowercase_underscore)
SEMANTIC_ALIASES: dict[str, tuple[str, ...]] = {
    "revenue": (
        "revenue",
        "total_revenue",
        "net_revenue",
        "gross_revenue",
        "sales",
        "total_sales",
        "gmv",
        "amount",
        "order_amount",
    ),
    "profit": (
        "profit",
        "net_profit",
        "gross_profit",
        "total_profit",
        "margin_amount",
        "earnings",
    ),
    "cost": (
        "cost",
        "total_cost",
        "cogs",
        "cost_of_goods_sold",
        "expense",
        "expenses",
        "total_expense",
        "marketing_spend",
        "spend",
        "ad_spend",
    ),
    "order_id": (
        "order_id",
        "transaction_id",
        "invoice_id",
        "order_no",
        "order_number",
    ),
    "orders_count": (
        "orders",
        "order_count",
        "total_orders",
        "num_orders",
        "transactions",
    ),
    "quantity": (
        "quantity",
        "qty",
        "units",
        "units_sold",
        "items_sold",
        "item_quantity",
    ),
    "discount_pct": (
        "discount_pct",
        "discount_percent",
        "discount_percentage",
        "discount_rate",
        "discount",
    ),
}


def _normalize_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def resolve_semantic_columns(df: pd.DataFrame) -> dict[str, str | None]:
    """Map canonical business roles to actual DataFrame column names."""
    norm_to_orig: dict[str, str] = {}
    for col in df.columns:
        norm = _normalize_col(str(col))
        if norm not in norm_to_orig:
            norm_to_orig[norm] = str(col)

    resolved: dict[str, str | None] = {}
    for role, aliases in SEMANTIC_ALIASES.items():
        match = None
        for alias in aliases:
            if alias in norm_to_orig:
                match = norm_to_orig[alias]
                break
        resolved[role] = match
    return resolved


def _safe_numeric_series(df: pd.DataFrame, col: str) -> pd.Series:
    if pd.api.types.is_numeric_dtype(df[col]):
        return pd.to_numeric(df[col], errors="coerce")
    cleaned = df[col].astype(str).str.replace(r"[,$%]", "", regex=True).str.strip()
    return pd.to_numeric(cleaned, errors="coerce")


def _sum_metric(df: pd.DataFrame, col: str | None) -> float | None:
    if not col or col not in df.columns:
        return None
    s = _safe_numeric_series(df, col).dropna()
    if s.empty:
        return None
    return float(s.sum())


def _count_orders(df: pd.DataFrame, col_map: dict[str, str | None]) -> tuple[float | None, list[str]]:
    order_id_col = col_map.get("order_id")
    if order_id_col and order_id_col in df.columns:
        non_null = df[order_id_col].dropna()
        return (float(non_null.nunique()) if not non_null.empty else 0.0), [order_id_col]
    orders_col = col_map.get("orders_count")
    if orders_col and orders_col in df.columns:
        val = _sum_metric(df, orders_col)
        return val, [orders_col]
    return None, []


def calc_total_revenue(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    return _sum_metric(df, col_map.get("revenue"))


def calc_total_profit(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    return _sum_metric(df, col_map.get("profit"))


def calc_total_cost(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    return _sum_metric(df, col_map.get("cost"))


def calc_total_orders(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    val, _ = _count_orders(df, col_map)
    return val


def calc_total_quantity(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    return _sum_metric(df, col_map.get("quantity"))


def calc_average_order_value(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    rev = calc_total_revenue(df, col_map)
    orders = calc_total_orders(df, col_map)
    if rev is None or orders is None or orders <= 0:
        return None
    return float(rev / orders)


def calc_profit_margin(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    rev = calc_total_revenue(df, col_map)
    profit = calc_total_profit(df, col_map)
    if rev is None or profit is None or abs(rev) < 1e-9:
        return None
    return float((profit / rev) * 100.0)


def calc_average_discount(df: pd.DataFrame, col_map: dict[str, str | None]) -> float | None:
    col = col_map.get("discount_pct")
    if not col or col not in df.columns:
        return None
    s = _safe_numeric_series(df, col).dropna()
    if s.empty:
        return None
    return float(s.mean())


def _pct_change(curr: float | None, prev: float | None) -> float | None:
    if curr is None or prev is None or abs(prev) < 1e-9:
        return None
    return round(((curr - prev) / abs(prev)) * 100.0, 2)


def apply_bi_filters(
    df: pd.DataFrame,
    date_col: str | None,
    date_from: str | None = None,
    date_to: str | None = None,
    dimension_filters: dict[str, list[str]] | None = None,
) -> pd.DataFrame:
    """Filter a DataFrame by date range and dimension selections."""
    filtered = df.copy()
    if date_col and date_col in filtered.columns and (date_from or date_to):
        dt = pd.to_datetime(filtered[date_col], errors="coerce")
        mask = pd.Series(True, index=filtered.index)
        if date_from:
            mask &= dt >= pd.to_datetime(date_from)
        if date_to:
            mask &= dt <= pd.to_datetime(date_to) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
        filtered = filtered[mask]

    if dimension_filters:
        for dim, values in dimension_filters.items():
            if dim in filtered.columns and values:
                allowed = {str(v) for v in values}
                filtered = filtered[filtered[dim].astype(str).isin(allowed)]
    return filtered


def compute_bi_dashboard(
    df: pd.DataFrame,
    profile: DataProfile,
    date_from: str | None = None,
    date_to: str | None = None,
    dimension_filters: dict[str, list[str]] | None = None,
) -> BiDashboardData:
    """Compute semantic KPIs, period comparisons, time series, and dimension breakdowns."""
    date_col = profile.date_column if profile.date_column in df.columns else None

    # Available filters come from the full dataset so users can always change selections
    dim_options: dict[str, list[str]] = {}
    for dim in profile.dimensions[:6]:
        if dim in df.columns:
            vals = sorted({str(v) for v in df[dim].dropna().unique().tolist()})[:50]
            dim_options[dim] = vals

    available_filters = {
        "date_column": date_col,
        "date_range": list(profile.date_range) if profile.date_range else None,
        "dimensions": dim_options,
    }

    filtered = apply_bi_filters(
        df,
        date_col=date_col,
        date_from=date_from,
        date_to=date_to,
        dimension_filters=dimension_filters,
    )

    col_map = resolve_semantic_columns(filtered)

    # Split into period buckets for previous-period comparison & sparklines
    period_buckets: list[pd.DataFrame] = []
    period_labels: list[str] = []
    freq = "W"
    if date_col and not filtered.empty:
        dt_df = filtered.copy()
        dt_df[date_col] = pd.to_datetime(dt_df[date_col], errors="coerce")
        dt_df = dt_df.dropna(subset=[date_col]).sort_values(date_col)
        if not dt_df.empty:
            freq = choose_period_freq(dt_df[date_col])
            grouped = dt_df.groupby(pd.Grouper(key=date_col, freq=freq))
            for ts, grp in grouped:
                if not grp.empty:
                    period_buckets.append(grp)
                    period_labels.append(ts.strftime("%Y-%m-%d"))

    def build_kpi(
        key: str,
        label: str,
        fmt: str,
        calc_fn,
        source_cols: list[str],
        missing_reason: str,
    ) -> KpiMetric:
        val = calc_fn(filtered, col_map)
        if val is None:
            return KpiMetric(
                key=key,
                label=label,
                format=fmt,  # type: ignore[arg-type]
                available=False,
                unavailable_reason=missing_reason,
                source_columns=source_cols,
            )

        sparkline: list[float] = []
        prev_val: float | None = None
        curr_period_val: float | None = None
        if len(period_buckets) >= 2:
            for b in period_buckets:
                v = calc_fn(b, col_map)
                if v is not None:
                    sparkline.append(round(v, 2))
            curr_period_val = calc_fn(period_buckets[-1], col_map)
            prev_val = calc_fn(period_buckets[-2], col_map)

        return KpiMetric(
            key=key,
            label=label,
            format=fmt,  # type: ignore[arg-type]
            available=True,
            source_columns=source_cols,
            value=round(val, 2),
            previous_value=round(prev_val, 2) if prev_val is not None else None,
            change_pct=_pct_change(curr_period_val, prev_val),
            sparkline=sparkline[-12:],
        )

    rev_col = col_map.get("revenue")
    prof_col = col_map.get("profit")
    cost_col = col_map.get("cost")
    _, order_cols = _count_orders(filtered, col_map)
    qty_col = col_map.get("quantity")
    disc_col = col_map.get("discount_pct")

    kpis = [
        build_kpi(
            "total_revenue",
            "Total Revenue",
            "currency",
            calc_total_revenue,
            [rev_col] if rev_col else [],
            "Requires a revenue/sales column (e.g., revenue, sales, amount).",
        ),
        build_kpi(
            "total_profit",
            "Total Profit",
            "currency",
            calc_total_profit,
            [prof_col] if prof_col else [],
            "Requires a profit column (e.g., profit, net_profit, gross_profit).",
        ),
        build_kpi(
            "total_orders",
            "Total Orders",
            "number",
            calc_total_orders,
            order_cols,
            "Requires an order identifier or count column (e.g., order_id, orders).",
        ),
        build_kpi(
            "average_order_value",
            "Average Order Value",
            "currency",
            calc_average_order_value,
            [c for c in ([rev_col] if rev_col else []) + order_cols],
            "Requires both revenue and order_id/orders columns.",
        ),
        build_kpi(
            "profit_margin",
            "Profit Margin",
            "percent",
            calc_profit_margin,
            [c for c in [prof_col, rev_col] if c],
            "Requires both profit and revenue columns.",
        ),
        build_kpi(
            "total_cost",
            "Total Costs",
            "currency",
            calc_total_cost,
            [cost_col] if cost_col else [],
            "Requires a cost/spend column (e.g., cost, cogs, marketing_spend).",
        ),
        build_kpi(
            "total_quantity",
            "Total Quantity",
            "number",
            calc_total_quantity,
            [qty_col] if qty_col else [],
            "Requires a quantity column (e.g., quantity, qty, units).",
        ),
        build_kpi(
            "average_discount",
            "Average Discount",
            "percent",
            calc_average_discount,
            [disc_col] if disc_col else [],
            "Requires a discount percentage column (e.g., discount_pct, discount).",
        ),
    ]

    # Multi-metric time series
    ts_cols: list[tuple[str, str]] = []
    for key, col in [("revenue", rev_col), ("profit", prof_col), ("cost", cost_col)]:
        if col and col in filtered.columns:
            ts_cols.append((key, col))
    if not ts_cols:
        for m in profile.metrics[:3]:
            if m in filtered.columns:
                ts_cols.append((m, m))

    time_series: list[dict[str, Any]] = []
    if period_buckets and ts_cols:
        for label, grp in zip(period_labels, period_buckets):
            point: dict[str, Any] = {"period": label}
            for key, col in ts_cols:
                val = _sum_metric(grp, col)
                point[key] = round(val, 2) if val is not None else 0.0
            ord_val = calc_total_orders(grp, col_map)
            if ord_val is not None:
                point["orders"] = round(ord_val, 2)
            time_series.append(point)

    ts_metric_keys = [k for k, _ in ts_cols]
    if time_series and "orders" in time_series[0]:
        ts_metric_keys.append("orders")

    # Dimension breakdowns (using revenue if available, else first metric)
    primary_col = rev_col or (profile.metrics[0] if profile.metrics else None)
    primary_label = "revenue" if rev_col else (primary_col or "count")
    dimension_breakdowns: list[DimensionBreakdown] = []

    if primary_col and primary_col in filtered.columns and not filtered.empty:
        for dim in profile.dimensions[:4]:
            if dim not in filtered.columns:
                continue
            grp = filtered.groupby(dim, dropna=False)
            rows_agg: list[DimensionBreakdownItem] = []
            grand_total = 0.0
            temp_rows: list[dict[str, Any]] = []
            for dim_val, sub in grp:
                p_val = _sum_metric(sub, primary_col) or 0.0
                grand_total += p_val
                temp_rows.append(
                    {
                        "value": str(dim_val) if pd.notna(dim_val) else "Unknown",
                        "revenue": round(calc_total_revenue(sub, col_map) or 0.0, 2) if rev_col else None,
                        "profit": round(calc_total_profit(sub, col_map) or 0.0, 2) if prof_col else None,
                        "cost": round(calc_total_cost(sub, col_map) or 0.0, 2) if cost_col else None,
                        "orders": round(calc_total_orders(sub, col_map) or 0.0, 2) if order_cols else None,
                        "primary_value": round(p_val, 2),
                    }
                )
            temp_rows.sort(key=lambda r: r["primary_value"], reverse=True)
            for r in temp_rows[:10]:
                share = round((r["primary_value"] / grand_total) * 100.0, 1) if abs(grand_total) > 1e-9 else 0.0
                rows_agg.append(DimensionBreakdownItem(**r, share_pct=share))

            if rows_agg:
                dimension_breakdowns.append(
                    DimensionBreakdown(
                        dimension=dim,
                        primary_metric=primary_label,
                        items=rows_agg,
                    )
                )

    return BiDashboardData(
        kpis=kpis,
        time_series=time_series,
        time_series_metrics=ts_metric_keys,
        dimension_breakdowns=dimension_breakdowns,
        available_filters=available_filters,
        row_count_filtered=int(len(filtered)),
    )
