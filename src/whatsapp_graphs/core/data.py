"""CSV loading and dataframe preparation helpers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from whatsapp_graphs.types import GraphBuildContext

REQUIRED_COLUMNS = frozenset({"timestamp", "author", "message"})


def list_csv_files(data_dir: Path) -> list[Path]:
    """Return available normalized WhatsApp CSV files in deterministic order."""
    if not data_dir.exists():
        return []
    return sorted(path for path in data_dir.glob("*.csv") if path.is_file())


def require_selected_csv(context: GraphBuildContext) -> Path:
    """Return the selected CSV file or raise a CLI-friendly error.

    Plot modules deliberately do not define dataset filenames. The selected CSV
    must come from ``whatsapp-graphs create`` or an explicit ``--csv-file`` value.
    """
    if context.csv_file is None:
        message = "No dataset selected. Use `whatsapp-graphs create` or pass `--csv-file`."
        raise ValueError(message)

    csv_file = context.csv_file
    if not csv_file.is_absolute() and not csv_file.exists():
        csv_file = context.data_dir / csv_file

    if not csv_file.exists():
        message = f"Selected dataset does not exist: {csv_file}"
        raise FileNotFoundError(message)

    return csv_file


def validate_required_columns(
    dataframe: pd.DataFrame,
    required_columns: frozenset[str] = REQUIRED_COLUMNS,
) -> None:
    """Validate that a dataframe contains the required WhatsApp export columns."""
    missing = required_columns - frozenset(dataframe.columns)
    if missing:
        message = (
            f"CSV must contain columns: {sorted(required_columns)}. "
            f"Missing: {sorted(missing)}"
        )
        raise ValueError(message)


def load_whatsapp_csv(
    csv_file: Path,
    *,
    fill_unknown_author: bool = True,
    drop_empty_authors: bool = False,
    fill_empty_message: bool = True,
    end_date: str | pd.Timestamp | None = None,
) -> pd.DataFrame:
    """Load a normalized WhatsApp CSV.

    Timestamps are parsed with UTC normalization and converted to timezone-naive
    values. This makes date comparisons deterministic even when source files mix
    naive timestamps and timezone-aware timestamps.
    """
    dataframe = pd.read_csv(csv_file)
    validate_required_columns(dataframe)

    dataframe["timestamp"] = pd.to_datetime(dataframe["timestamp"], errors="coerce", utc=True)
    dataframe = dataframe.dropna(subset=["timestamp"]).copy()
    dataframe["timestamp"] = dataframe["timestamp"].dt.tz_convert(None)

    if end_date is not None:
        dataframe = dataframe[dataframe["timestamp"] <= pd.to_datetime(end_date)].copy()

    if fill_unknown_author:
        dataframe["author"] = dataframe["author"].fillna("Unknown")
    else:
        dataframe = dataframe.dropna(subset=["author"]).copy()

    dataframe["author"] = dataframe["author"].astype(str).str.strip()

    if drop_empty_authors:
        dataframe = dataframe[dataframe["author"] != ""].copy()
    else:
        dataframe.loc[dataframe["author"] == "", "author"] = "Unknown"

    if fill_empty_message:
        dataframe["message"] = dataframe["message"].fillna("").astype(str)
    else:
        dataframe["message"] = dataframe["message"].astype(str)

    return dataframe.sort_values("timestamp").reset_index(drop=True)


def add_message_length(
    dataframe: pd.DataFrame,
    *,
    message_col: str = "message",
    output_col: str = "message_length",
) -> pd.DataFrame:
    """Return a copy with a character-length column."""
    dataframe = dataframe.copy()
    dataframe[output_col] = dataframe[message_col].fillna("").astype(str).str.len()
    return dataframe


def author_map_by_frequency(
    dataframe: pd.DataFrame,
    *,
    author_col: str = "author",
    message_col: str = "message",
) -> dict[str, str]:
    """Create stable ``Person 1``, ``Person 2``, ... labels by message volume."""
    author_order = (
        dataframe.groupby(author_col)[message_col]
        .size()
        .reset_index(name="message_total")
        .sort_values(["message_total", author_col], ascending=[False, True])
        .reset_index(drop=True)
    )
    return {
        str(author): f"Person {index + 1}"
        for index, author in enumerate(author_order[author_col])
    }
