"""Unit tests for central semantic metric definitions and BI dashboard engine."""

from __future__ import annotations

import pandas as pd
import pytest

from app.analytics.metrics import (
    calc_average_discount,
    calc_average_order_value,
    calc_profit_margin,
    calc_total_cost,
    calc_total_orders,
    calc_total_profit,
    calc_total_quantity,
    calc_total_revenue,
    compute_bi_dashboard,
    resolve_semantic_columns,
)
from app.processing.cleaner import clean_dataframe
from app.processing.profiler import profile_dataframe


def _sample_orders_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "date": "2026-10-01",
                "region": "West",
                "channel": "Organic",
                "order_id": "ORD-1",
                "total_sales": 100.0,
                "net_profit": 30.0,
                "cogs": 70.0,
                "qty": 2,
                "discount_percent": 10.0,
            },
            {
                "date": "2026-10-01",
                "region": "West",
                "channel": "Organic",
                "order_id": "ORD-1",  # duplicate order_id (2 line items in same order)
                "total_sales": 50.0,
                "net_profit": 15.0,
                "cogs": 35.0,
                "qty": 1,
                "discount_percent": 0.0,
            },
            {
                "date": "2026-10-15",
                "region": "East",
                "channel": "Paid",
                "order_id": "ORD-2",
                "total_sales": 250.0,
                "net_profit": 75.0,
                "cogs": 175.0,
                "qty": 5,
                "discount_percent": None,  # missing discount should not count as 0
            },
        ]
    )


def test_semantic_aliases_and_all_eight_metrics():
    df = _sample_orders_df()
    col_map = resolve_semantic_columns(df)

    assert col_map["revenue"] == "total_sales"
    assert col_map["profit"] == "net_profit"
    assert col_map["cost"] == "cogs"
    assert col_map["order_id"] == "order_id"
    assert col_map["quantity"] == "qty"
    assert col_map["discount_pct"] == "discount_percent"

    assert calc_total_revenue(df, col_map) == pytest.approx(400.0)
    assert calc_total_profit(df, col_map) == pytest.approx(120.0)
    assert calc_total_cost(df, col_map) == pytest.approx(280.0)
    assert calc_total_orders(df, col_map) == pytest.approx(2.0)  # COUNT DISTINCT(order_id)
    assert calc_total_quantity(df, col_map) == pytest.approx(8.0)
    assert calc_average_order_value(df, col_map) == pytest.approx(200.0)
    assert calc_profit_margin(df, col_map) == pytest.approx(30.0)
    assert calc_average_discount(df, col_map) == pytest.approx(5.0)  # avg(10, 0), ignoring NaN


def test_safe_division_and_missing_columns():
    df = pd.DataFrame(
        {
            "date": ["2026-10-01", "2026-10-08"],
            "region": ["North", "South"],
            "revenue": [0.0, 0.0],
            "profit": [0.0, 0.0],
        }
    )
    col_map = resolve_semantic_columns(df)
    assert calc_total_orders(df, col_map) is None
    assert calc_average_order_value(df, col_map) is None
    assert calc_profit_margin(df, col_map) is None  # avoids division by zero

    profile = profile_dataframe(df)
    cleaned = clean_dataframe(df, profile)
    bi = compute_bi_dashboard(cleaned, profile)

    kpi_by_key = {k.key: k for k in bi.kpis}
    assert kpi_by_key["total_revenue"].available is True
    assert kpi_by_key["total_orders"].available is False
    assert "order_id" in (kpi_by_key["total_orders"].unavailable_reason or "")
    assert kpi_by_key["total_cost"].available is False


def test_bi_dashboard_filtering_and_breakdowns():
    df = _sample_orders_df()
    profile = profile_dataframe(df)
    cleaned = clean_dataframe(df, profile)

    bi_all = compute_bi_dashboard(cleaned, profile)
    assert bi_all.row_count_filtered == 3
    assert len(bi_all.time_series) == 2
    assert len(bi_all.dimension_breakdowns) >= 1

    # Filter to West region only
    bi_west = compute_bi_dashboard(
        cleaned,
        profile,
        dimension_filters={"region": ["West"]},
    )
    assert bi_west.row_count_filtered == 2
    kpis_west = {k.key: k for k in bi_west.kpis}
    assert kpis_west["total_revenue"].value == pytest.approx(150.0)
    assert kpis_west["total_orders"].value == pytest.approx(1.0)
    assert kpis_west["average_order_value"].value == pytest.approx(150.0)
