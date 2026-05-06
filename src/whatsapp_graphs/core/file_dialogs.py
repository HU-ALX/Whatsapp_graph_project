"""Native file-dialog helpers for interactive graph generation."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox


def _dialog_root() -> tk.Tk:
    """Create a hidden Tk root window for native file dialogs."""
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    return root


def choose_csv_file(
    data_dir: Path,
    *,
    title: str = "Choose WhatsApp CSV file",
) -> Path | None:
    """Open a native file explorer rooted at `data_dir` and return a CSV path.

    Returns `None` when the user cancels. This helper is intentionally small so
    graph scripts can import and call it directly when an interactive workflow is
    useful outside the CLI.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    root = _dialog_root()
    try:
        selected_path = filedialog.askopenfilename(
            parent=root,
            title=title,
            initialdir=str(data_dir.resolve()),
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
    finally:
        root.destroy()

    return Path(selected_path) if selected_path else None


def choose_optional_annotation_file(
    annotations_dir: Path,
    *,
    title: str = "Choose annotation file",
) -> Path | None:
    """Ask whether to use an annotation file, then open a JSON file dialog.

    Returns `None` when the user chooses not to use annotations or cancels the
    file selection. JSON is used because the files contain chart metadata, not
    executable Python code.
    """
    annotations_dir.mkdir(parents=True, exist_ok=True)
    root = _dialog_root()
    try:
        wants_annotation = messagebox.askyesno(
            title="Use annotation file?",
            message="Do you want to apply an annotation file to this graph?",
            parent=root,
        )
        if not wants_annotation:
            return None

        selected_path = filedialog.askopenfilename(
            parent=root,
            title=title,
            initialdir=str(annotations_dir.resolve()),
            filetypes=[("JSON annotation files", "*.json"), ("All files", "*.*")],
        )
    finally:
        root.destroy()

    return Path(selected_path) if selected_path else None
