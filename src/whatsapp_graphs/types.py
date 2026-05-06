"""Shared application types."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import plotly.graph_objects as go


@dataclass(frozen=True, slots=True)
class GraphBuildContext:
    """Runtime inputs shared by every graph builder.

    The dataset is selected at runtime. This keeps every plot module generic and
    prevents hidden dependencies on a specific CSV filename.
    """

    data_dir: Path
    csv_file: Path | None = None
    annotations_dir: Path = Path("annotations")
    annotation_file: Path | None = None
    use_default_annotations: bool = True


BuildContextLike = GraphBuildContext | Path
FigureBuilder = Callable[[GraphBuildContext], go.Figure]


def ensure_build_context(context_or_data_dir: BuildContextLike) -> GraphBuildContext:
    """Convert a legacy data-directory argument into a graph build context."""
    if isinstance(context_or_data_dir, GraphBuildContext):
        return context_or_data_dir
    return GraphBuildContext(data_dir=context_or_data_dir)


@dataclass(frozen=True, slots=True)
class PlotSpec:
    """Metadata and factory function for one graph.

    The CLI works with this interface only. Adding a new graph therefore means
    adding a new module with a ``PLOT_SPEC`` object; the CLI does not need to be
    edited for every new plot.
    """

    name: str
    description: str
    build: FigureBuilder
    output_filename: str
