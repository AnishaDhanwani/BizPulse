"""Tests for deterministic analytics engine."""

from app.ingestion.loader import load_sample_dataframe
from app.processing.profiler import profile_dataframe
from app.processing.cleaner import clean_dataframe
from app.analytics.engine import run_analytics


def test_sample_analytics_finds_west_pro_drop():
    df, _ = load_sample_dataframe()
    profile = profile_dataframe(df)
    cleaned = clean_dataframe(df, profile)
    findings = run_analytics(cleaned, profile)

    assert len(findings) > 0
    rev_period = [f for f in findings if f.id == "period_revenue"]
    assert len(rev_period) == 1
    f = rev_period[0]
    assert f.change_pct is not None and f.change_pct < 0
    assert len(f.top_drivers) > 0
    assert f.top_drivers[0].value == "West"
