"""Reusable JSON-driven Plotly annotation helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import plotly.graph_objects as go

from whatsapp_graphs.types import GraphBuildContext

AnnotationPayload = dict[str, Any]


class AnnotationFileError(ValueError):
    """Raised when an annotation JSON file cannot be interpreted."""


def load_annotation_payload(annotation_file: Path) -> AnnotationPayload:
    """Load and validate the top-level annotation JSON payload."""
    if not annotation_file.exists():
        message = f"Annotation file does not exist: {annotation_file}"
        raise FileNotFoundError(message)

    with annotation_file.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    if not isinstance(payload, dict):
        message = "Annotation file must contain a JSON object at the top level."
        raise AnnotationFileError(message)

    return payload


def _items_from_payload(payload: AnnotationPayload, key: str) -> list[dict[str, Any]]:
    """Return a list of dictionary items from a payload key."""
    raw_items = payload.get(key, [])
    if raw_items is None:
        return []
    if not isinstance(raw_items, list):
        message = f"Annotation payload field '{key}' must be a list."
        raise AnnotationFileError(message)

    items: list[dict[str, Any]] = []
    for raw_item in raw_items:
        if not isinstance(raw_item, dict):
            message = f"Each item in '{key}' must be a JSON object."
            raise AnnotationFileError(message)
        items.append(raw_item)
    return items


def _annotation_kwargs(item: dict[str, Any]) -> dict[str, Any]:
    """Convert a JSON annotation item into Plotly annotation keyword arguments."""
    kwargs = dict(item)
    font_size = kwargs.pop("font_size", None)
    font_color = kwargs.pop("font_color", None)
    font_family = kwargs.pop("font_family", None)

    if font_size is not None or font_color is not None or font_family is not None:
        font: dict[str, Any] = dict(kwargs.get("font", {}))
        if font_size is not None:
            font["size"] = font_size
        if font_color is not None:
            font["color"] = font_color
        if font_family is not None:
            font["family"] = font_family
        kwargs["font"] = font

    kwargs.setdefault("showarrow", False)
    kwargs.setdefault("yref", "paper")
    kwargs.setdefault("xanchor", "left")
    kwargs.setdefault("align", "left")
    return kwargs


def apply_annotation_file(figure: go.Figure, annotation_file: Path) -> None:
    """Apply shapes and annotations from a JSON file to a Plotly figure."""
    payload = load_annotation_payload(annotation_file)

    for shape in _items_from_payload(payload, "shapes"):
        figure.add_shape(**shape)

    for annotation in _items_from_payload(payload, "annotations"):
        figure.add_annotation(**_annotation_kwargs(annotation))


def apply_graph_annotations(
    figure: go.Figure,
    context: GraphBuildContext,
    default_filename: str,
) -> None:
    """Apply a custom annotation file, a default file, or no annotation.

    Precedence:
    1. `context.annotation_file`, when supplied.
    2. `context.annotations_dir / default_filename`, when default annotations are enabled.
    3. No annotation.
    """
    if context.annotation_file is not None:
        apply_annotation_file(figure, context.annotation_file)
        return

    if not context.use_default_annotations:
        return

    default_file = context.annotations_dir / default_filename
    if default_file.exists():
        apply_annotation_file(figure, default_file)
