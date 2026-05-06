"""Monthly stylometric convergence chart based on character n-gram profiles."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics import pairwise_distances
from sklearn.preprocessing import normalize

from whatsapp_graphs.core.annotations import apply_graph_annotations
from whatsapp_graphs.core.data import (
    author_map_by_frequency,
    load_whatsapp_csv,
    require_selected_csv,
)
from whatsapp_graphs.core.plot_style import apply_base_layout, style_xaxis, style_yaxis
from whatsapp_graphs.core.stats import is_in_any_window, parse_highlight_windows
from whatsapp_graphs.core.text import clean_message_stylometry
from whatsapp_graphs.types import BuildContextLike, PlotSpec, ensure_build_context


@dataclass(frozen=True, slots=True)
class WritingStyleConvergenceConfig:
    """Configuration for the writing-style convergence graph."""

    min_messages_per_month: int = 5
    ngram_range: tuple[int, int] = (3, 5)
    min_df: int = 2
    max_features: int = 3000
    line_color: str = "rgba(120,120,120,0.85)"
    point_color: str = "rgba(140,140,140,0.75)"
    highlight_point_color: str = "rgba(228,87,86,0.88)"
    highlight_bar_color: str = "rgba(228,87,86,0.16)"
    highlight_windows: list[tuple[str, str]] = field(
        default_factory=lambda: [("2022-02-01", "2022-08-01")],
    )


def prepare_author_month_text(
    dataframe: pd.DataFrame,
    config: WritingStyleConvergenceConfig,
) -> pd.DataFrame:
    """Clean messages and aggregate them to author-month text profiles."""
    dataframe = dataframe.copy()
    dataframe["month"] = dataframe["timestamp"].dt.to_period("M").dt.to_timestamp()

    author_map = author_map_by_frequency(dataframe)
    dataframe["author_anon"] = dataframe["author"].map(author_map)
    dataframe["clean_message"] = dataframe["message"].apply(clean_message_stylometry)
    dataframe = dataframe[dataframe["clean_message"].str.len() > 0].copy()

    if dataframe.empty:
        raise ValueError("No usable messages remain after cleaning.")

    aggregated = (
        dataframe.groupby(["author_anon", "month"], as_index=False)
        .agg(
            message_count=("clean_message", "size"),
            total_chars=("clean_message", lambda series: int(series.str.len().sum())),
            text=("clean_message", lambda series: " ".join(series.astype(str))),
        )
    )
    aggregated = aggregated[aggregated["message_count"] >= config.min_messages_per_month].copy()
    aggregated = aggregated.sort_values(["month", "author_anon"]).reset_index(drop=True)

    if len(aggregated) < 2:
        message = (
            "Not enough author-month samples after filtering. "
            "Lower min_messages_per_month or use a larger dataset."
        )
        raise ValueError(message)

    return aggregated


def build_ngram_profiles(
    aggregated: pd.DataFrame,
    config: WritingStyleConvergenceConfig,
) -> Any:
    """Vectorize author-month text into row-normalized character n-gram profiles."""
    vectorizer = CountVectorizer(
        analyzer="char",
        ngram_range=config.ngram_range,
        min_df=config.min_df,
        max_features=config.max_features,
        lowercase=False,
    )
    ngram_counts = vectorizer.fit_transform(aggregated["text"])

    if ngram_counts.shape[1] < 2:
        message = (
            "Too few character n-gram features were learned. "
            "Try lowering min_df or using more data."
        )
        raise ValueError(message)

    return normalize(ngram_counts, norm="l1", axis=1)


def compute_monthly_convergence(
    aggregated: pd.DataFrame,
    ngram_profiles: Any,
) -> pd.DataFrame:
    """Compute mean pairwise cosine distance between active participants by month."""
    monthly_rows: list[dict[str, int | float | pd.Timestamp]] = []

    for month, month_dataframe in aggregated.groupby("month", sort=True):
        row_indices = month_dataframe.index.to_numpy()
        if len(row_indices) < 2:
            continue

        distances = pairwise_distances(ngram_profiles[row_indices], metric="cosine")
        upper_triangle = distances[np.triu_indices_from(distances, k=1)]

        monthly_rows.append(
            {
                "month": month,
                "n_authors": int(len(row_indices)),
                "n_pairs": int(len(upper_triangle)),
                "mean_pairwise_cosine_distance": float(upper_triangle.mean()),
                "median_pairwise_cosine_distance": float(np.median(upper_triangle)),
                "min_pairwise_cosine_distance": float(upper_triangle.min()),
                "max_pairwise_cosine_distance": float(upper_triangle.max()),
                "sd_pairwise_cosine_distance": (
                    float(upper_triangle.std(ddof=1)) if len(upper_triangle) > 1 else 0.0
                ),
                "total_messages": int(month_dataframe["message_count"].sum()),
            },
        )

    month_convergence = pd.DataFrame(monthly_rows).sort_values("month").reset_index(drop=True)
    if month_convergence.empty:
        message = "No months with at least two active participants remained after filtering."
        raise ValueError(message)
    return month_convergence


def add_highlight_metadata(
    month_convergence: pd.DataFrame,
    config: WritingStyleConvergenceConfig,
) -> pd.DataFrame:
    """Add period labels and hover text for highlighted date windows."""
    month_convergence = month_convergence.copy()
    highlight_windows = parse_highlight_windows(config.highlight_windows)
    month_convergence["is_highlighted"] = month_convergence["month"].apply(
        lambda timestamp: is_in_any_window(timestamp, highlight_windows),
    )
    month_convergence["period"] = np.where(
        month_convergence["is_highlighted"],
        "Vacation / preparation",
        "Other months",
    )
    month_convergence["hover_label"] = (
        "<b>Month:</b> "
        + month_convergence["month"].dt.strftime("%Y-%m")
        + "<br><b>Active participants:</b> "
        + month_convergence["n_authors"].astype(str)
        + "<br><b>Participant pairs:</b> "
        + month_convergence["n_pairs"].astype(str)
        + "<br><b>Total messages:</b> "
        + month_convergence["total_messages"].astype(str)
        + "<br><b>Mean pairwise cosine distance:</b> "
        + month_convergence["mean_pairwise_cosine_distance"].round(4).astype(str)
        + "<br><b>Median pairwise cosine distance:</b> "
        + month_convergence["median_pairwise_cosine_distance"].round(4).astype(str)
    )
    return month_convergence


def build_figure(
    context_or_data_dir: BuildContextLike,
    config: WritingStyleConvergenceConfig | None = None,
) -> go.Figure:
    """Build the monthly writing-style convergence figure."""
    config = config or WritingStyleConvergenceConfig()
    context = ensure_build_context(context_or_data_dir)
    dataframe = load_whatsapp_csv(require_selected_csv(context))
    aggregated = prepare_author_month_text(dataframe, config)
    ngram_profiles = build_ngram_profiles(aggregated, config)
    month_convergence = compute_monthly_convergence(aggregated, ngram_profiles)
    month_convergence = add_highlight_metadata(month_convergence, config)

    highlight_windows = parse_highlight_windows(config.highlight_windows)
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=month_convergence["month"],
            y=month_convergence["mean_pairwise_cosine_distance"],
            mode="lines+markers",
            line={"color": config.line_color, "width": 2.5},
            marker={
                "size": 9,
                "color": np.where(
                    month_convergence["is_highlighted"],
                    config.highlight_point_color,
                    config.point_color,
                ),
                "line": {"color": "rgba(255,255,255,0.95)", "width": 1},
            },
            text=month_convergence["hover_label"],
            hovertemplate="%{text}<extra></extra>",
            showlegend=False,
        ),
    )

    for start, end in highlight_windows:
        figure.add_vrect(
            x0=start,
            x1=end,
            fillcolor=config.highlight_bar_color,
            opacity=1.0,
            layer="below",
            line_width=0,
        )

    apply_base_layout(
        figure,
        title="<b>Planning and holiday periods show similar chat behavior</b>",
        centered_title=True,
        margin={"t": 100, "r": 40, "l": 70, "b": 70},
        hovermode="closest",
    )
    style_xaxis(figure, title="<b>Month</b>", showgrid=True)
    style_yaxis(
        figure,
        title="<b>Mean pairwise cosine distance (lower = more similar)</b>",
        showgrid=True,
        zeroline=True,
        zerolinecolor="rgba(120,120,120,0.25)",
    )

    apply_graph_annotations(figure, context, "writing_style_convergence.json")
    return figure


PLOT_SPEC = PlotSpec(
    name="writing-style-convergence",
    description="Tracks monthly writing-style similarity using character n-gram profiles.",
    build=build_figure,
    output_filename="writing_style_convergence.html",
)
