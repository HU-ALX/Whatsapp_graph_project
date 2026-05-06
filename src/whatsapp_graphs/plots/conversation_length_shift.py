"""Before/after conversation average-message-length distribution."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

from whatsapp_graphs.core.annotations import apply_graph_annotations
from whatsapp_graphs.core.data import add_message_length, load_whatsapp_csv, require_selected_csv
from whatsapp_graphs.core.plot_style import apply_base_layout, style_xaxis, style_yaxis
from whatsapp_graphs.core.stats import (
    add_centered_moving_average,
    align_histograms,
    build_unit_histogram,
    normalize_count_column,
)
from whatsapp_graphs.types import BuildContextLike, PlotSpec, ensure_build_context


@dataclass(frozen=True, slots=True)
class ConversationLengthShiftConfig:
    """Configuration for the conversation length shift graph."""

    conversation_gap_minutes: int = 10
    min_messages: int = 10
    cutoff_date: str = "2024-01-01"
    x_axis_cutoff: int = 150
    moving_average_window: int = 7
    color_before_bar: str = "rgba(120, 150, 180, 0.35)"
    color_after_bar: str = "rgba(190, 140, 140, 0.35)"
    color_before_line: str = "#636EFA"
    color_after_line: str = "#E45756"


def build_conversations(
    csv_file: Path,
    config: ConversationLengthShiftConfig,
) -> pd.DataFrame:
    """Split the message stream into conversations by inactivity gap."""
    dataframe = load_whatsapp_csv(csv_file)
    dataframe = add_message_length(dataframe)

    gap_threshold = pd.Timedelta(minutes=config.conversation_gap_minutes)
    dataframe["time_diff"] = dataframe["timestamp"].diff()
    dataframe["new_conversation"] = dataframe["time_diff"] > gap_threshold
    dataframe["conversation_id"] = dataframe["new_conversation"].cumsum()

    conversations = (
        dataframe.groupby("conversation_id")
        .agg(
            start_time=("timestamp", "min"),
            end_time=("timestamp", "max"),
            message_count=("timestamp", "size"),
            total_chars=("message_length", "sum"),
        )
        .reset_index()
    )
    conversations["avg_message_length"] = (
        conversations["total_chars"] / conversations["message_count"]
    )
    return conversations[conversations["message_count"] >= config.min_messages].copy()


def build_before_after_histograms(
    conversations: pd.DataFrame,
    config: ConversationLengthShiftConfig,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build normalized before/after histograms with moving-average smoothing."""
    cutoff = pd.to_datetime(config.cutoff_date)
    before_dataframe = conversations[conversations["start_time"] < cutoff]
    after_dataframe = conversations[conversations["start_time"] >= cutoff]

    hist_before = build_unit_histogram(before_dataframe["avg_message_length"])
    hist_after = build_unit_histogram(after_dataframe["avg_message_length"])
    hist_before, hist_after = align_histograms(
        [hist_before, hist_after],
        max_bin=config.x_axis_cutoff,
    )

    hist_before = normalize_count_column(hist_before)
    hist_after = normalize_count_column(hist_after)
    hist_before = add_centered_moving_average(hist_before, window=config.moving_average_window)
    hist_after = add_centered_moving_average(hist_after, window=config.moving_average_window)
    return hist_before, hist_after


def build_figure(
    context_or_data_dir: BuildContextLike,
    config: ConversationLengthShiftConfig | None = None,
) -> go.Figure:
    """Build the before/after conversation-length distribution figure."""
    config = config or ConversationLengthShiftConfig()
    context = ensure_build_context(context_or_data_dir)
    conversations = build_conversations(require_selected_csv(context), config)
    hist_before, hist_after = build_before_after_histograms(conversations, config)

    figure = go.Figure()
    figure.add_trace(
        go.Bar(
            x=hist_before["bin"],
            y=hist_before["count"],
            name="Before moving in",
            marker_color=config.color_before_bar,
        ),
    )
    figure.add_trace(
        go.Bar(
            x=hist_after["bin"],
            y=hist_after["count"],
            name="After moving in",
            marker_color=config.color_after_bar,
        ),
    )
    figure.add_trace(
        go.Scatter(
            x=hist_before["bin"],
            y=hist_before["moving_avg"],
            mode="lines",
            name="Before moving average",
            line={"color": config.color_before_line, "width": 3},
        ),
    )
    figure.add_trace(
        go.Scatter(
            x=hist_after["bin"],
            y=hist_after["moving_avg"],
            mode="lines",
            name="After moving average",
            line={"color": config.color_after_line, "width": 3},
        ),
    )

    apply_base_layout(
        figure,
        title="Longer conversations after moving in together",
    )
    figure.update_layout(barmode="overlay", bargap=0)
    style_xaxis(
        figure,
        title="Average message length (characters)",
        range=[0, config.x_axis_cutoff],
    )
    style_yaxis(figure, title="Fraction of conversations", rangemode="tozero")
    apply_graph_annotations(figure, context, "conversation_length_shift.json")
    return figure


PLOT_SPEC = PlotSpec(
    name="conversation-length-shift",
    description="Compares before/after distributions of average message length per conversation.",
    build=build_figure,
    output_filename="conversation_length_shift.html",
)
