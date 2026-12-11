"""Load CSV and Excel files into pandas DataFrames."""

from __future__ import annotations

import io
from pathlib import Path
import pandas as pd

SAMPLE_DATA_PATH = Path(__file__).resolve().parents[2] / "sample_data" / "business_sample.csv"


def load_dataframe_from_bytes(content: bytes, filename: str) -> pd.DataFrame:
    """Parse uploaded CSV or Excel bytes into a DataFrame."""
    lower = filename.lower()
    if lower.endswith(".csv"):
        try:
            return pd.read_csv(io.BytesIO(content))
        except UnicodeDecodeError:
            return pd.read_csv(io.BytesIO(content), encoding="latin-1")
    if lower.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(content))
    raise ValueError(f"Unsupported file format '{filename}'. Please upload a .csv or .xlsx file.")


def load_sample_dataframe() -> tuple[pd.DataFrame, str]:
    """Load the built-in general-purpose business sample dataset."""
    if not SAMPLE_DATA_PATH.exists():
        raise FileNotFoundError(f"Sample dataset not found at {SAMPLE_DATA_PATH}")
    return pd.read_csv(SAMPLE_DATA_PATH), SAMPLE_DATA_PATH.name
