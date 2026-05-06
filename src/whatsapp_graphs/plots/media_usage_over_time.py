"""Monthly media usage chart for image and sticker messages."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import pandas as pd
import plotly.graph_objects as go

from whatsapp_graphs.core.annotations import apply_graph_annotations
from whatsapp_graphs.core.data import load_whatsapp_csv, require_selected_csv
from whatsapp_graphs.core.plot_style import apply_base_layout, style_xaxis, style_yaxis
from whatsapp_graphs.core.text import detect_media_type
from whatsapp_graphs.types import BuildContextLike, PlotSpec, ensure_build_context


@dataclass(frozen=True, slots=True)
class MediaUsageConfig:
    """Configuration for the media usage over time graph."""

    end_date: str = "2025-01-31"
    annotation_date: str = "2022-07-01"
    moving_average_window: int = 6
    media_colors: Mapping[str, str] = field(
        default_factory=lambda: {"Image": "#1f77b4", "Sticker": "#b0afaf"},
    )
    media_keywords: Mapping[str, str] = field(
        default_factory=lambda: {"Image": "image omitted", "Sticker": "sticker omitted"},
    )


def build_monthly_media_counts(
    dataframe: pd.DataFrame,
    config: MediaUsageConfig,
) -> pd.DataFrame:
    """Compute monthly moving averages for detected media-message categories."""
    dataframe = dataframe.copy()
    dataframe["media_type"] = dataframe["message"].apply(
        lambda message: detect_media_type(message, config.media_keywords),
    )

    media_dataframe = dataframe.dropna(subset=["media_type"]).copy()
    if media_dataframe.empty:
        raise ValueError("No image or sticker messages were found in the dataset.")

    media_dataframe["month"] = media_dataframe["timestamp"].dt.to_period("M").dt.to_timestamp()
    monthly_media = (
        media_dataframe.groupby(["month", "media_type"])
        .size()
        .reset_index(name="count")
        .sort_values(["media_type", "month"])
    )
    monthly_media["moving_avg"] = monthly_media.groupby("media_type")["count"].transform(
        lambda series: series.rolling(window=config.moving_average_window, min_periods=1).mean(),
    )
    return monthly_media


def build_figure(
    context_or_data_dir: BuildContextLike,
    config: MediaUsageConfig | None = None,
) -> go.Figure:
    """Build the image/sticker usage figure."""
    config = config or MediaUsageConfig()
    context = ensure_build_context(context_or_data_dir)
    dataframe = load_whatsapp_csv(require_selected_csv(context), end_date=config.end_date)
    monthly_media = build_monthly_media_counts(dataframe, config)
    figure = go.Figure()

    for media_type, media_dataframe in monthly_media.groupby("media_type", sort=True):
        figure.add_trace(
            go.Scatter(
                x=media_dataframe["month"],
                y=media_dataframe["moving_avg"],
                mode="lines",
                name=str(media_type),
                line={"color": config.media_colors.get(str(media_type)), "width": 2.5},
                hovertemplate=(
                    f"<b>{media_type}</b>"
                    "<br>Month: %{x|%Y-%m}"
                    "<br>Moving average: %{y:.2f}"
                    "<extra></extra>"
                ),
            ),
        )

    apply_base_layout(
        figure,
        title="<b>No time for stickers</b>",
        hovermode="x unified",
    )
    figure.update_layout(legend={"font": {"size": 14, "family": "Arial", "color": "#7A7A7A"}})
    style_xaxis(figure, title="Month", showgrid=False)
    style_yaxis(
        figure,
        title=(
            f"({config.moving_average_window}-Month moving average) "
            "Amount of messages per month with media"
        ),
        showgrid=False,
    )

    apply_graph_annotations(figure, context, "media_usage_over_time.json")
    return figure


PLOT_SPEC = PlotSpec(
    name="media-usage-over-time",
    description="Shows image and sticker message moving averages by month.",
    build=build_figure,
    output_filename="media_usage_over_time.html",
)
