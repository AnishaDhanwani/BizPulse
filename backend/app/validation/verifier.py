"""Number verification guardrail: checks every number in LLM output against deterministic findings."""

from __future__ import annotations

import re
from app.models import Finding, ValidationResult

# Matches numbers like 14.2, -9.1, 18,400, 18400.50 (ignoring dates like 2026-11-30 or W49)
_DATE_OR_WEEK_PATTERN = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b|\b\d{4}-W\d{1,2}\b|\bW\d{1,2}\b")
_NUMBER_PATTERN = re.compile(r"(?<![A-Za-z0-9_])-?\d{1,3}(?:,\d{3})*(?:\.\d+)?|-?\d+(?:\.\d+)?")


def _extract_numbers(text: str) -> list[float]:
    cleaned = _DATE_OR_WEEK_PATTERN.sub(" ", text)
    results: list[float] = []
    for match in _NUMBER_PATTERN.findall(cleaned):
        raw = match.replace(",", "")
        try:
            results.append(float(raw))
        except ValueError:
            continue
    return results


def _collect_source_numbers(finding: Finding) -> list[float]:
    nums: list[float] = []
    for val in (finding.current_value, finding.previous_value, finding.change_abs, finding.change_pct, finding.significance):
        if val is not None:
            nums.append(float(val))
            nums.append(abs(float(val)))

    for d in finding.top_drivers:
        for val in (d.previous_value, d.current_value, d.delta, d.contribution_pct):
            nums.append(float(val))
            nums.append(abs(float(val)))

    for pt in finding.series:
        nums.append(float(pt.value))

    for v in finding.metadata.values():
        if isinstance(v, (int, float)):
            nums.append(float(v))
            nums.append(abs(float(v)))

    # Also include any numbers explicitly present in summary_fact or period count
    nums.extend(_extract_numbers(finding.summary_fact))
    if finding.series:
        nums.append(float(len(finding.series)))
    return nums


def _is_close_to_any(num: float, source_nums: list[float]) -> bool:
    for src in source_nums:
        # Allow rounding tolerance (e.g., 14.23 -> 14.2 or 14, or 19,200 -> 19200)
        tol = max(0.15, abs(src) * 0.015)
        if abs(num - src) <= tol:
            return True
    return False


def verify_insight_numbers(texts: list[str], finding: Finding) -> ValidationResult:
    """Verify that every number cited in the insight text exists in the source finding."""
    combined = " ".join(t for t in texts if t)
    cited = _extract_numbers(combined)
    source_nums = _collect_source_numbers(finding)

    unverified: list[float] = []
    for num in cited:
        if not _is_close_to_any(num, source_nums):
            unverified.append(num)

    passed = len(unverified) == 0
    notes = (
        f"Verified {len(cited)} cited number(s) against deterministic finding."
        if passed
        else f"Flagged {len(unverified)} unverified number(s): {unverified}"
    )
    return ValidationResult(
        passed=passed,
        checked_numbers=cited,
        unverified_numbers=unverified,
        notes=notes,
    )
