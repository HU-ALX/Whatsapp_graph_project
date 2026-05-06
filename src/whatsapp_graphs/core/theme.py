"""Shared chart theme values."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlotTheme:
    """Visual defaults shared by all charts."""

    background_color: str = "#ffffff"
    grid_color: str = "rgba(120,120,120,0.15)"
    text_color: str = "#7A7A7A"
    title_color: str = "#8B8B8B"
    highlight_red: str = "#E45756"
    font_family: str = "Arial"


DEFAULT_THEME = PlotTheme()
