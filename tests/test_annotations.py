from pathlib import Path

import plotly.graph_objects as go
import pytest

from whatsapp_graphs.core.annotations import AnnotationFileError, apply_annotation_file


def test_apply_annotation_file_adds_shape_and_annotation(tmp_path: Path) -> None:
    annotation_file = tmp_path / "annotation.json"
    annotation_file.write_text(
        """
        {
          "shapes": [
            {"type": "line", "x0": 1, "x1": 1, "y0": 0, "y1": 1, "xref": "x", "yref": "paper"}
          ],
          "annotations": [
            {"x": 1, "y": 1, "text": "Example", "font_size": 12}
          ]
        }
        """,
        encoding="utf-8",
    )
    figure = go.Figure()

    apply_annotation_file(figure, annotation_file)

    assert len(figure.layout.shapes) == 1
    assert len(figure.layout.annotations) == 1
    assert figure.layout.annotations[0].text == "Example"
    assert figure.layout.annotations[0].font.size == 12


def test_apply_annotation_file_rejects_non_list_annotations(tmp_path: Path) -> None:
    annotation_file = tmp_path / "annotation.json"
    annotation_file.write_text('{"annotations": {"x": 1}}', encoding="utf-8")

    with pytest.raises(AnnotationFileError):
        apply_annotation_file(go.Figure(), annotation_file)
