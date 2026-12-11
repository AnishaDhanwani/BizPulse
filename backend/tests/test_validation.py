"""Tests for number verification guardrails."""

from app.models import Finding
from app.validation.verifier import verify_insight_numbers


def test_verifier_passes_valid_numbers():
    finding = Finding(
        id="period_revenue",
        kind="period_change",
        metric="revenue",
        period="2026-W49 vs W48",
        current_value=71050.0,
        previous_value=77400.0,
        change_abs=-6350.0,
        change_pct=-8.2,
        significance=0.92,
        summary_fact="revenue dropped 8.2% week-over-week from 77,400.00 to 71,050.00.",
    )
    res = verify_insight_numbers(
        texts=["Revenue dropped 8.2% from 77,400 to 71,050."],
        finding=finding,
    )
    assert res.passed is True
    assert res.unverified_numbers == []


def test_verifier_flags_hallucinated_number():
    finding = Finding(
        id="period_revenue",
        kind="period_change",
        metric="revenue",
        period="2026-W49 vs W48",
        current_value=71050.0,
        previous_value=77400.0,
        change_abs=-6350.0,
        change_pct=-8.2,
        significance=0.92,
        summary_fact="revenue dropped 8.2% week-over-week.",
    )
    res = verify_insight_numbers(
        texts=["Revenue dropped 42.5% due to 999 lost accounts."],
        finding=finding,
    )
    assert res.passed is False
    assert 42.5 in res.unverified_numbers
    assert 999.0 in res.unverified_numbers
