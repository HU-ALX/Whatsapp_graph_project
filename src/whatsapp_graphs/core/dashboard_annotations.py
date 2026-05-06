"""Helpers used by the Streamlit annotation dashboard.

The dashboard edits annotations against an already-generated Plotly HTML file.
For preview and HTML export we do not parse and rebuild the full Plotly figure;
instead, we inject a small JavaScript snippet that appends the dashboard-created
shapes and annotations to the existing Plotly graph. This keeps the dashboard
simple and preserves the original graph exactly as it was exported.
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, TypeAlias

AnnotationItem: TypeAlias = dict[str, Any]
AnnotationPayload: TypeAlias = dict[str, Any]

HEX_COLOR_PATTERN = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
SAFE_FILE_STEM_PATTERN = re.compile(r"[^A-Za-z0-9_-]+")


def build_annotation_payload(
    *,
    name: str,
    shapes: list[AnnotationItem],
    annotations: list[AnnotationItem],
) -> AnnotationPayload:
    """Create the JSON structure used by reusable annotation files."""
    return {
        "name": name.strip() or "preview",
        "shapes": shapes,
        "annotations": annotations,
    }


def build_line_shape(
    *,
    x0: str,
    x1: str,
    y0: str,
    y1: str,
    xref: str,
    yref: str,
    color: str,
    width: int,
) -> AnnotationItem:
    """Build a Plotly line-shape dictionary from dashboard form fields.

    Coordinates are entered as text because they may be numbers, paper-space
    values, or date strings such as ``2022-07-01``. Numeric-looking values are
    converted to ``float`` so Plotly can use them as paper/data coordinates;
    other values are kept as strings for date/category axes.
    """
    _validate_reference(xref, field_name="Line x reference", valid_values={"x", "paper"})
    _validate_reference(yref, field_name="Line y reference", valid_values={"y", "paper"})
    _validate_hex_color(color, field_name="Line HTML colour")

    return {
        "type": "line",
        "xref": xref,
        "yref": yref,
        "x0": _parse_coordinate(x0, field_name="Line x0"),
        "x1": _parse_coordinate(x1, field_name="Line x1"),
        "y0": _parse_coordinate(y0, field_name="Line y0"),
        "y1": _parse_coordinate(y1, field_name="Line y1"),
        "line": {
            "color": color.strip(),
            "width": width,
        },
    }


def build_text_annotation(
    *,
    x: str,
    y: str,
    xref: str,
    yref: str,
    text: str,
    bold: bool,
    text_color: str,
    font_size: int,
    xanchor: str,
    align: str,
) -> AnnotationItem:
    """Build a Plotly text annotation dictionary from dashboard form fields."""
    _validate_reference(xref, field_name="Text x reference", valid_values={"x", "paper"})
    _validate_reference(yref, field_name="Text y reference", valid_values={"y", "paper"})
    _validate_reference(xanchor, field_name="Text anchor", valid_values={"left", "center", "right"})
    _validate_reference(align, field_name="Text align", valid_values={"left", "center", "right"})
    _validate_hex_color(text_color, field_name="Text HTML colour")

    clean_text = text.strip()
    if not clean_text:
        raise ValueError("Text cannot be empty.")

    escaped_text = html.escape(clean_text).replace("\n", "<br>")
    if bold:
        escaped_text = f"<b>{escaped_text}</b>"

    return {
        "xref": xref,
        "yref": yref,
        "x": _parse_coordinate(x, field_name="Text x"),
        "y": _parse_coordinate(y, field_name="Text y"),
        "text": escaped_text,
        "showarrow": False,
        "xanchor": xanchor,
        "align": align,
        "font": {
            "size": font_size,
            "color": text_color.strip(),
        },
    }


def parse_positive_integer(value: str, *, field_name: str) -> int:
    """Parse a required positive integer from a text input field."""
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} is required.")

    try:
        parsed = int(stripped)
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a whole number.") from exc

    if parsed <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return parsed


def html_with_annotation_preview(base_html: str, payload: AnnotationPayload) -> str:
    """Return Plotly HTML that previews dashboard annotations.

    The injected script waits for the Plotly graph div, appends the dashboard
    items to any existing shapes/annotations, and calls ``Plotly.relayout``.
    This is intentionally lightweight: the original graph HTML remains intact.
    """
    script = _annotation_injection_script(payload)
    return _inject_before_body_end(base_html, script)


def write_annotation_payload(
    *,
    annotations_dir: Path,
    name: str,
    payload: AnnotationPayload,
    overwrite: bool,
) -> Path:
    """Write reusable annotation JSON into the annotations directory."""
    safe_name = _safe_file_stem(name)
    if not safe_name:
        raise ValueError("Annotation file name is required.")

    annotations_dir.mkdir(parents=True, exist_ok=True)
    output_path = annotations_dir / f"{safe_name}.json"
    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"Annotation already exists: {output_path}. Enable overwrite to replace it."
        )

    payload_to_write = dict(payload)
    payload_to_write["name"] = safe_name
    output_path.write_text(
        json.dumps(payload_to_write, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return output_path


def write_annotated_graph_html(
    *,
    exports_dir: Path,
    source_graph: Path,
    base_html: str,
    payload: AnnotationPayload,
) -> Path:
    """Export the current graph preview, including dashboard annotations, as HTML."""
    exports_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_path = exports_dir / f"{source_graph.stem}_annotated_{timestamp}.html"
    output_path.write_text(html_with_annotation_preview(base_html, payload), encoding="utf-8")
    return output_path


def _parse_coordinate(value: str, *, field_name: str) -> float | str:
    """Parse a coordinate while preserving date/category strings."""
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} is required.")

    try:
        return float(stripped)
    except ValueError:
        return stripped


def _validate_reference(value: str, *, field_name: str, valid_values: set[str]) -> None:
    """Validate selectbox values before they are written to annotation JSON."""
    if value not in valid_values:
        valid = ", ".join(sorted(valid_values))
        raise ValueError(f"{field_name} must be one of: {valid}.")


def _validate_hex_color(value: str, *, field_name: str) -> None:
    """Validate a required HTML hex colour field."""
    if not value.strip():
        raise ValueError(f"{field_name} is required.")
    if not HEX_COLOR_PATTERN.fullmatch(value.strip()):
        raise ValueError(f"{field_name} must be an HTML hex colour such as #e45756.")


def _safe_file_stem(value: str) -> str:
    """Convert user-entered names into conservative file stems."""
    stem = SAFE_FILE_STEM_PATTERN.sub("_", value.strip())
    stem = re.sub(r"_+", "_", stem).strip("_")
    return stem


def _inject_before_body_end(base_html: str, script: str) -> str:
    """Insert JavaScript before ``</body>`` when possible, otherwise append it."""
    body_end = base_html.lower().rfind("</body>")
    if body_end == -1:
        return f"{base_html}\n{script}"
    return f"{base_html[:body_end]}\n{script}\n{base_html[body_end:]}"


def _annotation_injection_script(payload: AnnotationPayload) -> str:
    """Build JavaScript that appends annotation items to the first Plotly graph."""
    shapes = payload.get("shapes", [])
    annotations = payload.get("annotations", [])
    script_payload = json.dumps(
        {
            "shapes": shapes if isinstance(shapes, list) else [],
            "annotations": annotations if isinstance(annotations, list) else [],
        },
        ensure_ascii=False,
    )

    return f"""
<script>
(function() {{
  const payload = {script_payload};

  function applyDashboardAnnotations() {{
    const graphDiv = document.querySelector('.plotly-graph-div');
    if (!graphDiv || !window.Plotly) {{
      return false;
    }}

    const existingShapes = Array.isArray(graphDiv.layout && graphDiv.layout.shapes)
      ? graphDiv.layout.shapes
      : [];
    const existingAnnotations = Array.isArray(graphDiv.layout && graphDiv.layout.annotations)
      ? graphDiv.layout.annotations
      : [];

    window.Plotly.relayout(graphDiv, {{
      shapes: existingShapes.concat(payload.shapes || []),
      annotations: existingAnnotations.concat(payload.annotations || [])
    }});
    return true;
  }}

  if (!applyDashboardAnnotations()) {{
    window.addEventListener('load', applyDashboardAnnotations);
    setTimeout(applyDashboardAnnotations, 250);
    setTimeout(applyDashboardAnnotations, 1000);
  }}
}})();
</script>
"""
