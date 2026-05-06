"""Streamlit dashboard for creating reusable annotation JSON files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Final

import streamlit as st
import streamlit.components.v1 as components

from whatsapp_graphs.core.dashboard_annotations import (
    AnnotationItem,
    AnnotationPayload,
    build_annotation_payload,
    build_line_shape,
    build_text_annotation,
    html_with_annotation_preview,
    parse_positive_integer,
    write_annotated_graph_html,
    write_annotation_payload,
)

DEFAULT_OUTPUTS_DIR: Final[Path] = Path("outputs")
DEFAULT_ANNOTATIONS_DIR: Final[Path] = Path("annotations")
DEFAULT_EXPORTS_DIR: Final[Path] = Path("exports")


def parse_args(argv: list[str]) -> argparse.Namespace:
    """Parse dashboard arguments passed after ``streamlit run ... --``."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--outputs-dir", type=Path, default=DEFAULT_OUTPUTS_DIR)
    parser.add_argument("--annotations-dir", type=Path, default=DEFAULT_ANNOTATIONS_DIR)
    parser.add_argument("--exports-dir", type=Path, default=DEFAULT_EXPORTS_DIR)
    args, _unknown = parser.parse_known_args(argv)
    return args


def discover_html_graphs(outputs_dir: Path) -> list[Path]:
    """Return generated HTML graph files sorted newest first."""
    if not outputs_dir.exists() or not outputs_dir.is_dir():
        return []
    html_files = (
        path
        for path in outputs_dir.iterdir()
        if path.is_file() and path.suffix.lower() == ".html"
    )
    return sorted(html_files, key=lambda path: path.stat().st_mtime, reverse=True)


def current_payload(name: str = "preview") -> AnnotationPayload:
    """Return the annotation payload currently held in Streamlit session state."""
    shapes: list[AnnotationItem] = list(st.session_state.line_shapes)
    annotations: list[AnnotationItem] = list(st.session_state.text_annotations)
    return build_annotation_payload(name=name, shapes=shapes, annotations=annotations)


def initialize_session_state() -> None:
    """Initialize dashboard session state containers."""
    if "line_shapes" not in st.session_state:
        st.session_state.line_shapes = []
    if "text_annotations" not in st.session_state:
        st.session_state.text_annotations = []


def reset_annotations() -> None:
    """Clear annotations currently being edited in the dashboard."""
    st.session_state.line_shapes = []
    st.session_state.text_annotations = []


def render_graph_viewer(outputs_dir: Path) -> tuple[Path | None, str | None]:
    """Render the graph selection and embedded HTML viewer with annotation preview."""
    graph_files = discover_html_graphs(outputs_dir)
    if not graph_files:
        st.info("No generated HTML graphs found. Create one first with `whatsapp-graphs create`.")
        return None, None

    selected_graph = st.selectbox(
        "Open graph",
        graph_files,
        format_func=lambda path: path.name,
    )
    base_html = selected_graph.read_text(encoding="utf-8")
    preview_html = html_with_annotation_preview(base_html, current_payload())
    components.html(preview_html, height=720, scrolling=True)
    return selected_graph, base_html


def render_line_form() -> None:
    """Render the form that adds a Plotly line shape."""
    with st.expander("Add line shape", expanded=True):
        with st.form("line_shape_form", clear_on_submit=False):
            col_ref_x, col_ref_y = st.columns(2)
            xref = col_ref_x.selectbox("Line x reference", ["x", "paper"], index=0)
            yref = col_ref_y.selectbox("Line y reference", ["paper", "y"], index=0)

            col_x0, col_x1 = st.columns(2)
            x0 = col_x0.text_input("Line x0", value="", placeholder="Example: 2022-07-01 or 0.5")
            x1 = col_x1.text_input("Line x1", value="", placeholder="Example: 2022-07-01 or 0.5")

            col_y0, col_y1 = st.columns(2)
            y0 = col_y0.text_input("Line y0", value="", placeholder="Example: 0")
            y1 = col_y1.text_input("Line y1", value="", placeholder="Example: 0.85")

            col_color, col_width = st.columns(2)
            color = col_color.text_input("Line HTML colour", value="", placeholder="#e45756")
            width_text = col_width.text_input("Line width", value="", placeholder="1")

            submitted = st.form_submit_button("Add line")
            if submitted:
                try:
                    shape = build_line_shape(
                        x0=x0,
                        x1=x1,
                        y0=y0,
                        y1=y1,
                        xref=xref,
                        yref=yref,
                        color=color,
                        width=parse_positive_integer(width_text, field_name="Line width"),
                    )
                    st.session_state.line_shapes.append(shape)
                    st.success("Line added.")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001 - Streamlit should show form errors.
                    st.error(str(exc))


def render_text_form() -> None:
    """Render the form that adds a Plotly text annotation."""
    with st.expander("Add text annotation", expanded=True):
        with st.form("text_annotation_form", clear_on_submit=False):
            text = st.text_area("Text", value="", placeholder="Write the annotation text here.")
            bold = st.checkbox("Make text bold", value=False)

            col_ref_x, col_ref_y = st.columns(2)
            xref = col_ref_x.selectbox("Text x reference", ["x", "paper"], index=0)
            yref = col_ref_y.selectbox("Text y reference", ["paper", "y"], index=0)

            col_x, col_y = st.columns(2)
            x = col_x.text_input("Text x", value="", placeholder="Example: 2022-07-01 or 0.5")
            y = col_y.text_input("Text y", value="", placeholder="Example: 0.85")

            col_color, col_size = st.columns(2)
            text_color = col_color.text_input("Text HTML colour", value="", placeholder="#7A7A7A")
            font_size_text = col_size.text_input("Font size", value="", placeholder="10")

            col_anchor, col_align = st.columns(2)
            xanchor = col_anchor.selectbox("Text anchor", ["left", "center", "right"], index=0)
            align = col_align.selectbox("Text align", ["left", "center", "right"], index=0)

            submitted = st.form_submit_button("Add text")
            if submitted:
                try:
                    annotation = build_text_annotation(
                        x=x,
                        y=y,
                        xref=xref,
                        yref=yref,
                        text=text,
                        bold=bold,
                        text_color=text_color,
                        font_size=parse_positive_integer(font_size_text, field_name="Font size"),
                        xanchor=xanchor,
                        align=align,
                    )
                    st.session_state.text_annotations.append(annotation)
                    st.success("Text annotation added.")
                    st.rerun()
                except Exception as exc:  # noqa: BLE001 - Streamlit should show form errors.
                    st.error(str(exc))


def item_summary(item: AnnotationItem) -> str:
    """Create a compact human-readable summary for a created item."""
    if item.get("type") == "line":
        return (
            f"line: x0={item.get('x0')}, x1={item.get('x1')}, "
            f"y0={item.get('y0')}, y1={item.get('y1')}"
        )
    return f"text: x={item.get('x')}, y={item.get('y')}"


def render_created_items() -> None:
    """Render the created line and text items with delete actions."""
    st.subheader("Created items")
    line_shapes: list[AnnotationItem] = list(st.session_state.line_shapes)
    text_annotations: list[AnnotationItem] = list(st.session_state.text_annotations)

    if not line_shapes and not text_annotations:
        st.caption("No line shapes or text annotations have been added yet.")
        return

    for index, shape in enumerate(line_shapes):
        with st.expander(f"Line {index + 1}: {item_summary(shape)}", expanded=False):
            st.code(json.dumps(shape, indent=2, ensure_ascii=False), language="json")
            if st.button("Delete line", key=f"delete_line_{index}"):
                del st.session_state.line_shapes[index]
                st.rerun()

    for index, annotation in enumerate(text_annotations):
        with st.expander(f"Text {index + 1}: {item_summary(annotation)}", expanded=False):
            st.code(json.dumps(annotation, indent=2, ensure_ascii=False), language="json")
            if st.button("Delete text", key=f"delete_text_{index}"):
                del st.session_state.text_annotations[index]
                st.rerun()


def render_current_payload(name: str) -> AnnotationPayload:
    """Render current annotation JSON and return the payload."""
    payload = current_payload(name)
    shapes = payload.get("shapes", [])
    annotations = payload.get("annotations", [])

    col_a, col_b = st.columns(2)
    col_a.metric("Line shapes", len(shapes) if isinstance(shapes, list) else 0)
    col_b.metric("Text annotations", len(annotations) if isinstance(annotations, list) else 0)

    with st.expander("Current annotation JSON", expanded=False):
        st.json(payload, expanded=False)
    return payload


def render_export_controls(
    *,
    annotations_dir: Path,
    exports_dir: Path,
    selected_graph: Path | None,
    base_html: str | None,
) -> None:
    """Render controls for exporting edited annotations and annotated graph HTML."""
    st.subheader("Export")
    annotation_name = st.text_input(
        "Annotation file name",
        value="",
        placeholder="Example: holiday_marker",
    )
    overwrite = st.checkbox("Overwrite annotation file if it exists", value=False)

    payload = render_current_payload(annotation_name or "preview")

    col_annotation, col_graph = st.columns(2)
    if col_annotation.button("Export annotation file", type="primary"):
        try:
            output_path = write_annotation_payload(
                annotations_dir=annotations_dir,
                name=annotation_name,
                payload=payload,
                overwrite=overwrite,
            )
            st.success(f"Saved annotation: {output_path}")
        except Exception as exc:  # noqa: BLE001 - Streamlit should show export errors.
            st.error(str(exc))

    if col_graph.button("Export annotated graph"):
        try:
            if selected_graph is None or base_html is None:
                message = "Select a graph before exporting annotated HTML."
                raise ValueError(message)
            output_path = write_annotated_graph_html(
                exports_dir=exports_dir,
                source_graph=selected_graph,
                base_html=base_html,
                payload=payload,
            )
            st.success(f"Saved annotated graph: {output_path}")
        except Exception as exc:  # noqa: BLE001 - Streamlit should show export errors.
            st.error(str(exc))

    col_clear, col_download = st.columns(2)
    if col_clear.button("Clear current annotations"):
        reset_annotations()
        st.rerun()

    with col_download:
        st.download_button(
            "Download JSON instead",
            data=json.dumps(payload, indent=2, ensure_ascii=False),
            file_name=f"{annotation_name.strip() or 'annotation'}.json",
            mime="application/json",
        )


def render_editor(
    *,
    annotations_dir: Path,
    exports_dir: Path,
    selected_graph: Path | None,
    base_html: str | None,
) -> None:
    """Render the annotation editor panel."""
    st.caption(
        "Use graph axis values for x/y when the reference is `x` or `y`; use numbers from 0 to 1 "
        "when the reference is `paper`. Colours must be HTML hex values such as `#e45756`."
    )
    render_line_form()
    render_text_form()
    render_created_items()
    render_export_controls(
        annotations_dir=annotations_dir,
        exports_dir=exports_dir,
        selected_graph=selected_graph,
        base_html=base_html,
    )


def main() -> None:
    """Run the annotation dashboard."""
    args = parse_args(sys.argv[1:])
    outputs_dir = args.outputs_dir
    annotations_dir = args.annotations_dir
    exports_dir = args.exports_dir

    st.set_page_config(page_title="WhatsApp Graph Annotation Dashboard", layout="wide")
    initialize_session_state()

    st.title("WhatsApp Graph Annotation Dashboard")
    st.write("Open a generated graph, create simple line and text annotations, then export JSON or HTML.")

    graph_column, editor_column = st.columns([1.45, 1])
    with graph_column:
        selected_graph, base_html = render_graph_viewer(outputs_dir)
    with editor_column:
        render_editor(
            annotations_dir=annotations_dir,
            exports_dir=exports_dir,
            selected_graph=selected_graph,
            base_html=base_html,
        )


if __name__ == "__main__":
    main()
