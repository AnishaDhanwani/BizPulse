"""Pydantic models for profiling, deterministic findings, insights, and validation."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ColumnProfile(BaseModel):
    name: str
    inferred_type: Literal["date", "metric", "dimension", "id_or_text"]
    dtype: str
    null_count: int
    null_pct: float
    unique_count: int
    sample_values: list[Any] = Field(default_factory=list)


class DataProfile(BaseModel):
    row_count: int
    column_count: int
    duplicate_rows: int
    date_column: str | None = None
    date_range: tuple[str, str] | None = None
    metrics: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    columns: list[ColumnProfile] = Field(default_factory=list)


class DriverContribution(BaseModel):
    dimension: str
    value: str
    previous_value: float
    current_value: float
    delta: float
    contribution_pct: float


class TimeSeriesPoint(BaseModel):
    period: str
    value: float


class Finding(BaseModel):
    id: str
    kind: Literal["period_change", "trend", "anomaly", "top_contributor"]
    metric: str
    period: str
    current_value: float | None = None
    previous_value: float | None = None
    change_abs: float | None = None
    change_pct: float | None = None
    significance: float = Field(ge=0.0, le=1.0)
    summary_fact: str
    top_drivers: list[DriverContribution] = Field(default_factory=list)
    series: list[TimeSeriesPoint] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ValidationResult(BaseModel):
    passed: bool
    checked_numbers: list[float] = Field(default_factory=list)
    unverified_numbers: list[float] = Field(default_factory=list)
    notes: str = ""


class Insight(BaseModel):
    finding_id: str
    headline: str
    explanation: str
    evidence: str
    impact: Literal["high", "medium", "low"]
    recommended_action: str
    confidence: float = Field(ge=0.0, le=1.0)
    validation: ValidationResult
    finding: Finding


class AnalysisResponse(BaseModel):
    dataset_name: str
    llm_mode: Literal["openai", "deterministic_fallback"]
    profile: DataProfile
    findings: list[Finding]
    insights: list[Insight]
    workspace_id: str | None = None
    dataset_id: str | None = None
    analysis_run_id: str | None = None
