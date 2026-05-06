"""Bar chart of high-link-activity hour blocks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from whatsapp_graphs.core.annotations import apply_graph_annotations
from whatsapp_graphs.core.data import load_whatsapp_csv, require_selected_csv
from whatsapp_graphs.core.plot_style import apply_base_layout, style_xaxis, style_yaxis
from whatsapp_graphs.core.text import clean_message_basic, count_actual_links, count_link_message
from whatsapp_graphs.core.time_bins import make_bin_label, ordered_hours_from_start
from whatsapp_graphs.types import BuildContextLike, PlotSpec, ensure_build_context

CountMode = Literal["actual_links", "link_messages"]
DenominatorMode = Literal["all_blocks", "active_only"]


@dataclass(frozen=True, slots=True)
class HourlyLinkActivityConfig:
    """Configuration for the high-link-activity graph."""

    count_mode: CountMode = "actual_links"
    day_start_hour: int = 6
    bin_hours: int = 1
    high_activity_threshold: int = 3
    denominator_mode: DenominatorMode = "all_blocks"
    highlight_bin_label: str = "00:00–01:00"
    highlight_red: str = "rgba(196, 74, 74, 0.95)"
    bar_color: str = "rgba(108, 133, 149, 0.80)"


def add_link_units(
    dataframe: pd.DataFrame,
    count_mode: CountMode,
) -> tuple[pd.DataFrame, str]:
    """Add the chosen link-count unit to the dataframe."""
    dataframe = dataframe.copy()
    dataframe["clean_message"] = dataframe["message"].apply(clean_message_basic)

    if count_mode == "actual_links":
        dataframe["link_units"] = dataframe["clean_message"].apply(count_actual_links)
        return dataframe, "links"

    dataframe["link_units"] = dataframe["clean_message"].apply(count_link_message)
    return dataframe, "messages containing links"


def build_day_hour_blocks(
    dataframe: pd.DataFrame,
    config: HourlyLinkActivityConfig,
) -> pd.DataFrame:
    """Aggregate messages to one row per analytical day-hour block."""
    dataframe = dataframe.copy()
    dataframe["analysis_time"] = dataframe["timestamp"] - pd.Timedelta(hours=config.day_start_hour)
    dataframe["analysis_day"] = dataframe["analysis_time"].dt.date
    dataframe["bin_start_hour"] = (
        dataframe["timestamp"].dt.hour // config.bin_hours
    ) * config.bin_hours
    dataframe["time_bin"] = dataframe["bin_start_hour"].apply(
        lambda hour: make_bin_label(hour, config.bin_hours),
    )

    blocks = (
        dataframe.groupby(["analysis_day", "bin_start_hour", "time_bin"], as_index=False)
        .agg(
            total_link_units=("link_units", "sum"),
            total_messages=("message", "size"),
            unique_authors=("author", "nunique"),
        )
    )

    ordered_hours = ordered_hours_from_start(config.day_start_hour, config.bin_hours)
    all_days = pd.DataFrame({"analysis_day": sorted(dataframe["analysis_day"].unique())})
    all_bins = pd.DataFrame({"bin_start_hour": ordered_hours})
    all_bins["time_bin"] = all_bins["bin_start_hour"].apply(
        lambda hour: make_bin_label(hour, config.bin_hours),
    )
    full_grid = all_days.merge(all_bins, how="cross")

    blocks = full_grid.merge(blocks, on=["analysis_day", "bin_start_hour", "time_bin"], how="left")
    blocks["total_link_units"] = blocks["total_link_units"].fillna(0)
    blocks["total_messages"] = blocks["total_messages"].fillna(0)
    blocks["unique_authors"] = blocks["unique_authors"].fillna(0)
    blocks["is_high_activity"] = (
        blocks["total_link_units"] > config.high_activity_threshold
    ).astype(int)
    return blocks


def summarize_hourly_activity(
    blocks: pd.DataFrame,
    config: HourlyLinkActivityConfig,
) -> pd.DataFrame:
    """Summarize high-activity hour-block instances per time bin."""
    if config.denominator_mode == "all_blocks":
        denominator_blocks = blocks.copy()
    elif config.denominator_mode == "active_only":
        denominator_blocks = blocks[blocks["total_link_units"] > 0].copy()
        if denominator_blocks.empty:
            raise ValueError("No active hour-blocks with links were found in the dataset.")
    else:
        raise ValueError("denominator_mode must be 'all_blocks' or 'active_only'.")

    high_activity_counts = (
        blocks.groupby(["bin_start_hour", "time_bin"], as_index=False)
        .agg(
            n_high_activity=("is_high_activity", "sum"),
            mean_units=("total_link_units", "mean"),
            median_units=("total_link_units", "median"),
            max_units=("total_link_units", "max"),
        )
    )
    denominator_summary = (
        denominator_blocks.groupby(["bin_start_hour", "time_bin"], as_index=False)
        .agg(n_blocks_for_percentage=("analysis_day", "size"))
    )
    plot_dataframe = high_activity_counts.merge(
        denominator_summary,
        on=["bin_start_hour", "time_bin"],
        how="left",
    )
    plot_dataframe["n_blocks_for_percentage"] = (
        plot_dataframe["n_blocks_for_percentage"].fillna(0).astype(int)
    )
    plot_dataframe["high_activity_rate_pct"] = np.where(
        plot_dataframe["n_blocks_for_percentage"] > 0,
        plot_dataframe["n_high_activity"] / plot_dataframe["n_blocks_for_percentage"] * 100,
        0,
    )
    return plot_dataframe


def order_plot_dataframe(
    plot_dataframe: pd.DataFrame,
    config: HourlyLinkActivityConfig,
) -> tuple[pd.DataFrame, list[str]]:
    """Order time bins from the configured analytical day start."""
    ordered_hours = ordered_hours_from_start(config.day_start_hour, config.bin_hours)
    bin_order = [make_bin_label(hour, config.bin_hours) for hour in ordered_hours]
    plot_dataframe = plot_dataframe.copy()
    plot_dataframe["time_bin"] = pd.Categorical(
        plot_dataframe["time_bin"],
        categories=bin_order,
        ordered=True,
    )
    return plot_dataframe.sort_values("time_bin"), bin_order


def build_figure(
    context_or_data_dir: BuildContextLike,
    config: HourlyLinkActivityConfig | None = None,
) -> go.Figure:
    """Build the high-link-activity hour-block figure."""
    config = config or HourlyLinkActivityConfig()
    context = ensure_build_context(context_or_data_dir)
    dataframe = load_whatsapp_csv(require_selected_csv(context))
    dataframe, unit_label = add_link_units(dataframe, config.count_mode)
    blocks = build_day_hour_blocks(dataframe, config)
    plot_dataframe = summarize_hourly_activity(blocks, config)
    plot_dataframe, bin_order = order_plot_dataframe(plot_dataframe, config)

    bar_colors = [
        config.highlight_red if time_bin == config.highlight_bin_label else config.bar_color
        for time_bin in plot_dataframe["time_bin"].astype(str)
    ]

    figure = go.Figure()
    figure.add_trace(
        go.Bar(
            x=plot_dataframe["time_bin"],
            y=plot_dataframe["n_high_activity"],
            name=f"Hours with > {config.high_activity_threshold} {unit_label}",
            marker={"color": bar_colors, "line": {"color": "rgba(255,255,255,0.8)", "width": 0.7}},
            customdata=np.stack(
                [
                    plot_dataframe["n_blocks_for_percentage"].astype(int),
                    plot_dataframe["high_activity_rate_pct"].round(2),
                    plot_dataframe["mean_units"].round(2),
                    plot_dataframe["median_units"].round(2),
                    plot_dataframe["max_units"].astype(int),
                ],
                axis=-1,
            ),
            hovertemplate=(
                "<b>Time block:</b> %{x}"
                "<br><b>High-activity definition:</b> "
                f"> {config.high_activity_threshold} {unit_label}"
                "<br><b>High-activity instances:</b> %{y}"
                "<br><b>Blocks used for percentage:</b> %{customdata[0]}"
                "<br><b>Share of selected blocks:</b> %{customdata[1]:.2f}%"
                "<br><b>Mean count in this hour:</b> %{customdata[2]}"
                "<br><b>Median count in this hour:</b> %{customdata[3]}"
                "<br><b>Maximum count in this hour:</b> %{customdata[4]}"
                "<extra></extra>"
            ),
        ),
    )

    apply_base_layout(
        figure,
        title="<b>Couple links up at the end of the day</b>",
        hovermode="x unified",
        margin={"l": 70, "r": 180, "t": 90, "b": 80},
    )
    style_xaxis(
        figure,
        title="<b>Time of day</b> (06:00 to next 06:00)",
        categoryorder="array",
        categoryarray=bin_order,
        showgrid=False,
    )
    style_yaxis(
        figure,
        title=f"<b>Number of hour-blocks with > {config.high_activity_threshold} {unit_label}</b>",
        showgrid=True,
        rangemode="tozero",
    )
    figure.update_layout(
        legend={
            "x": 1.02,
            "y": 1,
            "xanchor": "left",
            "yanchor": "top",
            "bgcolor": "rgba(255,255,255,0.85)",
            "bordercolor": "rgba(0,0,0,0.08)",
            "borderwidth": 1,
        },
    )
    apply_graph_annotations(figure, context, "hourly_link_activity.json")
    return figure


PLOT_SPEC = PlotSpec(
    name="hourly-link-activity",
    description="Counts high-link-activity analytical hour blocks by time of day.",
    build=build_figure,
    output_filename="hourly_link_activity.html",
)
