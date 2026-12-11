"""Deterministic data profiling: column types, date detection, nulls, duplicates."""

from __future__ import annotations

import warnings
import pandas as pd

from app.models import ColumnProfile, DataProfile

DATE_NAME_HINTS = ("date", "day", "week", "month", "year", "time", "timestamp", "created", "period")
ID_NAME_HINTS = ("id", "uuid", "code", "sku", "email", "phone", "url", "name")


def _looks_like_date(series: pd.Series, col_name: str) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if pd.api.types.is_numeric_dtype(series):
        return False
    non_null = series.dropna().astype(str).head(50)
    if non_null.empty:
        return False
    name_lower = col_name.lower()
    has_hint = any(hint in name_lower for hint in DATE_NAME_HINTS)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(non_null, errors="coerce")
    success_rate = float(parsed.notna().mean())
    if has_hint and success_rate >= 0.7:
        return True
    return success_rate >= 0.9


def _infer_column_type(series: pd.Series, col_name: str, row_count: int) -> str:
    if _looks_like_date(series, col_name):
        return "date"
    if pd.api.types.is_bool_dtype(series):
        return "dimension"
    if pd.api.types.is_numeric_dtype(series):
        name_lower = col_name.lower()
        if any(name_lower == hint or name_lower.endswith(f"_{hint}") for hint in ("id", "zip", "postal")):
            return "id_or_text"
        return "metric"
    # Try numeric coercion for string columns formatted like "$1,234.50"
    cleaned = (
        series.dropna()
        .astype(str)
        .head(50)
        .str.replace(r"[,$%]", "", regex=True)
        .str.strip()
    )
    if not cleaned.empty:
        coerced = pd.to_numeric(cleaned, errors="coerce")
        if float(coerced.notna().mean()) >= 0.85:
            return "metric"

    unique_count = int(series.nunique(dropna=True))
    name_lower = col_name.lower()
    if any(name_lower == hint or name_lower.endswith(f"_{hint}") for hint in ID_NAME_HINTS):
        if unique_count > max(20, int(row_count * 0.5)):
            return "id_or_text"
    if unique_count <= max(50, int(row_count * 0.35)):
        return "dimension"
    return "id_or_text"


def profile_dataframe(df: pd.DataFrame) -> DataProfile:
    """Profile a DataFrame into dates, metrics, dimensions, and data quality stats."""
    row_count = int(len(df))
    col_count = int(len(df.columns))
    duplicate_rows = int(df.duplicated().sum())

    columns: list[ColumnProfile] = []
    date_candidates: list[str] = []
    metrics: list[str] = []
    dimensions: list[str] = []

    for col in df.columns:
        series = df[col]
        inferred = _infer_column_type(series, str(col), row_count)
        null_count = int(series.isna().sum())
        null_pct = round((null_count / row_count * 100.0) if row_count > 0 else 0.0, 2)
        unique_count = int(series.nunique(dropna=True))
        samples = [
            v.item() if hasattr(v, "item") else str(v)
            for v in series.dropna().head(3).tolist()
        ]

        columns.append(
            ColumnProfile(
                name=str(col),
                inferred_type=inferred,  # type: ignore[arg-type]
                dtype=str(series.dtype),
                null_count=null_count,
                null_pct=null_pct,
                unique_count=unique_count,
                sample_values=samples,
            )
        )

        if inferred == "date":
            date_candidates.append(str(col))
        elif inferred == "metric":
            metrics.append(str(col))
        elif inferred == "dimension":
            dimensions.append(str(col))

    date_col = date_candidates[0] if date_candidates else None
    date_range: tuple[str, str] | None = None
    if date_col:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed_dates = pd.to_datetime(df[date_col], errors="coerce").dropna()
        if not parsed_dates.empty:
            date_range = (
                parsed_dates.min().strftime("%Y-%m-%d"),
                parsed_dates.max().strftime("%Y-%m-%d"),
            )

    return DataProfile(
        row_count=row_count,
        column_count=col_count,
        duplicate_rows=duplicate_rows,
        date_column=date_col,
        date_range=date_range,
        metrics=metrics,
        dimensions=dimensions,
        columns=columns,
    )
