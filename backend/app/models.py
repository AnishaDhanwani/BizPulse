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


class KpiMetric(BaseModel):
    key: str
    label: str
    format: Literal["currency", "number", "percent"]
    available: bool
    unavailable_reason: str | None = None
    source_columns: list[str] = Field(default_factory=list)
    value: float | None = None
    previous_value: float | None = None
    change_pct: float | None = None
    sparkline: list[float] = Field(default_factory=list)


class DimensionBreakdownItem(BaseModel):
    value: str
    revenue: float | None = None
    profit: float | None = None
    cost: float | None = None
    orders: float | None = None
    primary_value: float
    share_pct: float


class DimensionBreakdown(BaseModel):
    dimension: str
    primary_metric: str
    items: list[DimensionBreakdownItem] = Field(default_factory=list)


class BiDashboardData(BaseModel):
    kpis: list[KpiMetric] = Field(default_factory=list)
    time_series: list[dict[str, Any]] = Field(default_factory=list)
    time_series_metrics: list[str] = Field(default_factory=list)
    dimension_breakdowns: list[DimensionBreakdown] = Field(default_factory=list)
    available_filters: dict[str, Any] = Field(default_factory=dict)
    row_count_filtered: int = 0


class AnalysisResponse(BaseModel):
    dataset_name: str
    llm_mode: Literal["openai", "deterministic_fallback"]
    profile: DataProfile
    findings: list[Finding]
    insights: list[Insight]
    bi: BiDashboardData | None = None
    workspace_id: str | None = None
    dataset_id: str | None = None
    analysis_run_id: str | None = None
    version_number: int | None = None
    logical_dataset_id: str | None = None
    storage_path: str | None = None
