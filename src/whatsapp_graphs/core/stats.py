"""Reusable statistical transformation helpers."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd


def parse_highlight_windows(
    windows: Sequence[tuple[str, str]],
) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """Convert string date windows to pandas timestamps."""
    return [(pd.to_datetime(start), pd.to_datetime(end)) for start, end in windows]


def is_in_any_window(
    timestamp: pd.Timestamp,
    windows: Sequence[tuple[pd.Timestamp, pd.Timestamp]],
) -> bool:
    """Return True when a timestamp falls within any inclusive date window."""
    return any(start <= timestamp <= end for start, end in windows)


def build_unit_histogram(values: pd.Series | np.ndarray) -> pd.DataFrame:
    """Build a one-unit/bin histogram for non-negative numeric values."""
    clean_values = pd.Series(values).dropna()
    if clean_values.empty:
        return pd.DataFrame({"bin": pd.Series(dtype=int), "count": pd.Series(dtype=float)})

    max_value = int(np.ceil(clean_values.max()))
    counts, edges = np.histogram(clean_values, bins=np.arange(0, max_value + 2, 1))

    return pd.DataFrame({"bin": edges[:-1].astype(int), "count": counts.astype(float)})


def align_histograms(
    histograms: Sequence[pd.DataFrame],
    *,
    max_bin: int | None = None,
) -> list[pd.DataFrame]:
    """Align histogram dataframes to the same integer bin index."""
    observed_max = 0
    for histogram in histograms:
        if not histogram.empty:
            observed_max = max(observed_max, int(histogram["bin"].max()))

    if max_bin is not None:
        observed_max = min(observed_max, int(max_bin))

    full_index = pd.DataFrame({"bin": np.arange(0, observed_max + 1)})
    aligned_histograms = []

    for histogram in histograms:
        merged = full_index.merge(histogram, on="bin", how="left").fillna({"count": 0})
        aligned_histograms.append(merged)

    return aligned_histograms


def normalize_count_column(dataframe: pd.DataFrame, *, count_col: str = "count") -> pd.DataFrame:
    """Normalize a count column to sum to 1, preserving all-zero inputs."""
    dataframe = dataframe.copy()
    total = dataframe[count_col].sum()
    if total > 0:
        dataframe[count_col] = dataframe[count_col] / total
    return dataframe


def add_centered_moving_average(
    dataframe: pd.DataFrame,
    *,
    source_col: str = "count",
    output_col: str = "moving_avg",
    window: int = 7,
) -> pd.DataFrame:
    """Add a centered rolling-average column."""
    dataframe = dataframe.copy()
    dataframe[output_col] = (
        dataframe[source_col].rolling(window=window, center=True, min_periods=1).mean()
    )
    return dataframe
