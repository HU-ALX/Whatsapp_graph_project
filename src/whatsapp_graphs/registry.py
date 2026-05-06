"""Automatic discovery of graph modules."""

from __future__ import annotations

import importlib
import pkgutil
from collections.abc import Iterator

from whatsapp_graphs import plots
from whatsapp_graphs.types import PlotSpec

PLOT_SPEC_NAME = "PLOT_SPEC"


def iter_plot_specs() -> Iterator[PlotSpec]:
    """Yield every `PLOT_SPEC` exposed by modules in `whatsapp_graphs.plots`."""
    for module_info in pkgutil.iter_modules(plots.__path__, f"{plots.__name__}."):
        if module_info.ispkg:
            continue

        module = importlib.import_module(module_info.name)
        plot_spec = getattr(module, PLOT_SPEC_NAME, None)

        if isinstance(plot_spec, PlotSpec):
            yield plot_spec


def get_plot_specs() -> dict[str, PlotSpec]:
    """Return graph specifications keyed by CLI-safe graph name."""
    return {plot_spec.name: plot_spec for plot_spec in iter_plot_specs()}
