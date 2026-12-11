"""Clean and prepare DataFrame for deterministic analytics."""

from __future__ import annotations

import warnings
import pandas as pd

from app.models import DataProfile


def clean_dataframe(df: pd.DataFrame, profile: DataProfile) -> pd.DataFrame:
    """Return a cleaned copy with parsed dates and numeric metrics."""
    cleaned = df.copy()
    cleaned = cleaned.drop_duplicates()

    if profile.date_column and profile.date_column in cleaned.columns:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            cleaned[profile.date_column] = pd.to_datetime(
                cleaned[profile.date_column], errors="coerce"
            )
        cleaned = cleaned.dropna(subset=[profile.date_column])

    for metric in profile.metrics:
        if metric in cleaned.columns and not pd.api.types.is_numeric_dtype(cleaned[metric]):
            as_str = (
                cleaned[metric]
                .astype(str)
                .str.replace(r"[,$%]", "", regex=True)
                .str.strip()
            )
            cleaned[metric] = pd.to_numeric(as_str, errors="coerce")

    for dim in profile.dimensions:
        if dim in cleaned.columns:
            cleaned[dim] = cleaned[dim].fillna("Unknown").astype(str).str.strip()

    return cleaned
