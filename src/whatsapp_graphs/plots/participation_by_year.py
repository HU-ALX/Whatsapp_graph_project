"""Horizontal stacked bar chart of conversation participation by year."""

from __future__ import annotations

from dataclasses import dataclass, field
import pandas as pd
import plotly.graph_objects as go

from whatsapp_graphs.core.annotations import apply_graph_annotations
from whatsapp_graphs.core.data import add_message_length, load_whatsapp_csv, require_selected_csv
from whatsapp_graphs.core.plot_style import apply_base_layout
from whatsapp_graphs.core.theme import DEFAULT_THEME
from whatsapp_graphs.types import BuildContextLike, PlotSpec, ensure_build_context


@dataclass(frozen=True, slots=True)
class ParticipationByYearConfig:
    """Configuration for the yearly participation graph."""

    years: list[int] = field(default_factory=lambda: [2021, 2022, 2023])
    max_message_length: int | None = None
    highlight_person: str = "Person 5"
    gestalt_colors: list[str] = field(
        default_factory=lambda: [
            "#9099A0",
            "#959D92",
            "#9B93A0",
            "#A6A186",
            "#8C9B99",
            "#A19586",
            "#9799A7",
            "#9BA08E",
            "#A09399",
            "#919C98",
        ],
    )


def build_yearly_proportions(
    dataframe: pd.DataFrame,
    years: list[int],
) -> tuple[pd.DataFrame, dict[int, pd.Series], list[str]]:
    """Build per-year author message-share table."""
    all_authors = dataframe["author"].drop_duplicates().tolist()
    yearly_props: dict[int, pd.Series] = {}
    yearly_counts: dict[int, pd.Series] = {}

    for year in years:
        start = pd.Timestamp(f"{year}-01-01")
        end = pd.Timestamp(f"{year}-12-31 23:59:59")
        year_dataframe = dataframe[
            (dataframe["timestamp"] >= start) & (dataframe["timestamp"] <= end)
        ]

        counts = year_dataframe["author"].value_counts().reindex(all_authors, fill_value=0)
        yearly_counts[year] = counts
        yearly_props[year] = counts / counts.sum() if counts.sum() > 0 else counts.astype(float)

    props_dataframe = pd.DataFrame(yearly_props).T
    props_dataframe.index.name = "Year"
    return props_dataframe, yearly_counts, list(all_authors)


def order_authors(
    dataframe: pd.DataFrame,
    props_dataframe: pd.DataFrame,
    all_authors: list[str],
    years: list[int],
) -> list[str]:
    """Order authors by first-year share, then late-join order."""
    first_year = years[0]
    first_year_active = props_dataframe.loc[first_year][props_dataframe.loc[first_year] > 0]
    initial_authors = first_year_active.sort_values(ascending=False).index.tolist()

    remaining_authors = [author for author in all_authors if author not in initial_authors]
    first_message_timestamp = dataframe.groupby("author")["timestamp"].min().to_dict()

    first_active_year: dict[str, int] = {}
    for author in remaining_authors:
        active_years = [year for year in years if props_dataframe.loc[year, author] > 0]
        first_active_year[author] = active_years[0] if active_years else 9999

    late_joiners = sorted(
        remaining_authors,
        key=lambda author: (first_active_year[author], first_message_timestamp[author]),
    )
    return [*initial_authors, *late_joiners]


def build_color_map(
    ordered_authors: list[str],
    author_map: dict[str, str],
    config: ParticipationByYearConfig,
) -> dict[str, str]:
    """Assign muted colors to participants and a red highlight to the configured person."""
    color_map: dict[str, str] = {}
    palette_index = 0

    for author in ordered_authors:
        anonymous_name = author_map[author]
        if anonymous_name == config.highlight_person:
            color_map[author] = DEFAULT_THEME.highlight_red
            continue

        color_map[author] = config.gestalt_colors[palette_index % len(config.gestalt_colors)]
        palette_index += 1

    return color_map


def add_participant_panel(
    figure: go.Figure,
    ordered_authors: list[str],
    author_map: dict[str, str],
    color_map: dict[str, str],
) -> None:
    """Add the custom participant panel on the left side of the chart."""
    panel_left = -0.02
    square_left = -0.01
    square_right = -0.04
    text_x = 0
    top_y = 0.92
    bottom_y = 0.10

    number_of_authors = max(len(ordered_authors), 1)
    step = 0 if number_of_authors == 1 else (top_y - bottom_y) / (number_of_authors - 1)

    figure.add_annotation(
        x=panel_left,
        y=0.98,
        xref="paper",
        yref="paper",
        text="<b>Participants</b>",
        showarrow=False,
        xanchor="left",
        yanchor="top",
        font={"size": 13, "color": "#333333"},
    )

    for index, author in enumerate(ordered_authors):
        y_position = top_y - index * step if number_of_authors > 1 else 0.5
        color = color_map[author]
        anonymous_name = author_map[author]

        figure.add_shape(
            type="rect",
            xref="paper",
            yref="paper",
            x0=square_left,
            x1=square_right,
            y0=y_position - 0.016,
            y1=y_position + 0.016,
            line={"color": color, "width": 1},
            fillcolor=color,
        )
        figure.add_annotation(
            x=text_x,
            y=y_position,
            xref="paper",
            yref="paper",
            text=anonymous_name,
            showarrow=False,
            xanchor="left",
            yanchor="middle",
            font={"size": 12, "color": "#333333"},
        )


def build_figure(
    context_or_data_dir: BuildContextLike,
    config: ParticipationByYearConfig | None = None,
) -> go.Figure:
    """Build the yearly participation figure."""
    config = config or ParticipationByYearConfig()
    context = ensure_build_context(context_or_data_dir)
    dataframe = load_whatsapp_csv(require_selected_csv(context), drop_empty_authors=True)
    dataframe = add_message_length(dataframe)

    if config.max_message_length is not None:
        dataframe = dataframe[dataframe["message_length"] <= config.max_message_length].copy()

    props_dataframe, _, all_authors = build_yearly_proportions(dataframe, config.years)
    ordered_authors = order_authors(dataframe, props_dataframe, all_authors, config.years)
    author_map = {author: f"Person {index + 1}" for index, author in enumerate(ordered_authors)}
    color_map = build_color_map(ordered_authors, author_map, config)

    figure = go.Figure()
    for author in ordered_authors:
        anonymous_name = author_map[author]
        values = [props_dataframe.loc[year, author] * 100 for year in config.years]
        figure.add_trace(
            go.Bar(
                x=values,
                y=[str(year) for year in config.years],
                orientation="h",
                name=anonymous_name,
                marker={"color": color_map[author], "line": {"color": "white", "width": 1}},
                hovertemplate=(
                    f"{anonymous_name}<br>"
                    "Year: %{y}<br>"
                    "Share: %{x:.1f}%<extra></extra>"
                ),
            ),
        )

    apply_base_layout(
        figure,
        title="Conversation Participation by Year",
        centered_title=True,
        showlegend=False,
        margin={"l": 120, "r": 40, "t": 80, "b": 60},
    )
    figure.update_layout(barmode="stack", bargap=0.35)
    figure.update_xaxes(
        title="Percentage of messages",
        range=[0, 100],
        ticksuffix="%",
        domain=[0.10, 0.75],
    )
    figure.update_yaxes(
        title="Year",
        type="category",
        categoryorder="array",
        categoryarray=[str(year) for year in config.years],
        automargin=True,
    )

    add_participant_panel(figure, ordered_authors, author_map, color_map)
    apply_graph_annotations(figure, context, "participation_by_year.json")
    return figure


PLOT_SPEC = PlotSpec(
    name="participation-by-year",
    description="Horizontal stacked bars showing each participant's message share by year.",
    build=build_figure,
    output_filename="participation_by_year.html",
)
