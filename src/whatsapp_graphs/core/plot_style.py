"""Shared Plotly styling helpers."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from whatsapp_graphs.core.theme import DEFAULT_THEME, PlotTheme


def apply_base_layout(
    figure: go.Figure,
    *,
    title: str,
    theme: PlotTheme = DEFAULT_THEME,
    centered_title: bool = False,
    hovermode: str | None = None,
    margin: dict[str, int] | None = None,
    showlegend: bool | None = None,
) -> None:
    """Apply the shared visual baseline used by all graphs."""
    title_config: dict[str, Any] = {
        "text": title,
        "font": {"size": 24, "family": theme.font_family, "color": theme.title_color},
    }
    if centered_title:
        title_config.update({"x": 0.5, "xanchor": "center"})

    layout_kwargs: dict[str, Any] = {
        "title": title_config,
        "plot_bgcolor": theme.background_color,
        "paper_bgcolor": theme.background_color,
        "font": {"family": theme.font_family, "color": theme.text_color},
    }
    if hovermode is not None:
        layout_kwargs["hovermode"] = hovermode
    if margin is not None:
        layout_kwargs["margin"] = margin
    if showlegend is not None:
        layout_kwargs["showlegend"] = showlegend

    figure.update_layout(**layout_kwargs)


def style_xaxis(
    figure: go.Figure,
    *,
    title: str,
    theme: PlotTheme = DEFAULT_THEME,
    showgrid: bool = False,
    **kwargs: Any,
) -> None:
    """Apply consistent x-axis styling."""
    figure.update_xaxes(
        title_text=title,
        title_font={"size": 16, "family": theme.font_family, "color": theme.text_color},
        tickfont={"size": 13, "family": theme.font_family, "color": theme.text_color},
        showline=True,
        linecolor=theme.text_color,
        ticks="outside",
        tickcolor=theme.text_color,
        showgrid=showgrid,
        gridcolor=theme.grid_color,
        **kwargs,
    )


def style_yaxis(
    figure: go.Figure,
    *,
    title: str,
    theme: PlotTheme = DEFAULT_THEME,
    showgrid: bool = True,
    **kwargs: Any,
) -> None:
    """Apply consistent y-axis styling."""
    figure.update_yaxes(
        title_text=title,
        title_font={"size": 16, "family": theme.font_family, "color": theme.text_color},
        tickfont={"size": 13, "family": theme.font_family, "color": theme.text_color},
        showline=True,
        linecolor=theme.text_color,
        ticks="outside",
        tickcolor=theme.text_color,
        showgrid=showgrid,
        gridcolor=theme.grid_color,
        **kwargs,
    )


def add_note(
    figure: go.Figure,
    *,
    x: Any,
    y: Any,
    text: str,
    xref: str | None = None,
    yref: str = "paper",
    xanchor: str = "left",
    align: str = "left",
    size: int = 10,
    theme: PlotTheme = DEFAULT_THEME,
    color: str | None = None,
) -> None:
    """Add a small HTML-enabled annotation."""
    annotation: dict[str, Any] = {
        "x": x,
        "y": y,
        "yref": yref,
        "font": {
            "size": size,
            "family": theme.font_family,
            "color": color or theme.text_color,
        },
        "showarrow": False,
        "xanchor": xanchor,
        "align": align,
        "text": text,
    }
    if xref is not None:
        annotation["xref"] = xref
    figure.add_annotation(**annotation)
