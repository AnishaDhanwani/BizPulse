"""Tests for auto-profiling and cleaning."""

import pandas as pd
from app.processing.profiler import profile_dataframe
from app.processing.cleaner import clean_dataframe


def test_profile_detects_date_metrics_and_dimensions():
    df = pd.DataFrame(
        {
            "date": ["2026-10-01", "2026-10-08", "2026-10-15"],
            "region": ["West", "East", "West"],
            "revenue": ["$1,200.50", "$950.00", "$1,400.00"],
            "orders": [10, 8, 12],
        }
    )
    profile = profile_dataframe(df)
    assert profile.date_column == "date"
    assert profile.date_range == ("2026-10-01", "2026-10-15")
    assert "revenue" in profile.metrics
    assert "orders" in profile.metrics
    assert "region" in profile.dimensions

    cleaned = clean_dataframe(df, profile)
    assert pd.api.types.is_numeric_dtype(cleaned["revenue"])
    assert cleaned["revenue"].iloc[0] == 1200.50
