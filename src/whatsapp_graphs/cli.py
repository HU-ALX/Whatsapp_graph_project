"""Command-line interface for converting data and generating WhatsApp graphs."""

from __future__ import annotations

import argparse
import subprocess
import sys
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import NoReturn, cast

from whatsapp_graphs.conversion import (
    DEFAULT_DATETIME_FORMAT,
    DeviceType,
    convert_raw_whatsapp_exports,
)
from whatsapp_graphs.core.data import list_csv_files
from whatsapp_graphs.core.file_dialogs import choose_csv_file, choose_optional_annotation_file
from whatsapp_graphs.core.menus import choose_from_menu
from whatsapp_graphs.registry import get_plot_specs
from whatsapp_graphs.types import GraphBuildContext, PlotSpec

DEFAULT_DATA_DIR = Path("data")
DEFAULT_RAW_DATA_DIR = Path("raw data")
DEFAULT_ANNOTATIONS_DIR = Path("annotations")
DEFAULT_OUTPUTS_DIR = Path("outputs")
DEFAULT_EXPORTS_DIR = Path("exports")


def build_parser() -> argparse.ArgumentParser:
    """Create the top-level CLI parser."""
    parser = argparse.ArgumentParser(
        prog="whatsapp-graphs",
        description="Generate Plotly graphs from converted WhatsApp CSV exports.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list", help="List available graph types.")

    create_parser = subparsers.add_parser(
        "create",
        help="Interactively choose a dataset, graph type, and optional annotation.",
    )
    create_parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    create_parser.add_argument("--annotations-dir", type=Path, default=DEFAULT_ANNOTATIONS_DIR)
    create_parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUTS_DIR)
    create_parser.add_argument("--show", action="store_true", help="Open the created graph.")

    show_parser = subparsers.add_parser("show", help="Open a saved graph in the browser.")
    show_parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUTS_DIR,
        help="Folder containing generated graph HTML files.",
    )
    show_parser.add_argument(
        "--exports-dir",
        type=Path,
        default=DEFAULT_EXPORTS_DIR,
        help="Folder containing dashboard-exported graph HTML files.",
    )
    show_parser.add_argument("--file", type=Path, default=None, help="Specific HTML file to open.")
    show_parser.add_argument(
        "--latest",
        action="store_true",
        help="Open the newest graph without showing the selection menu.",
    )

    run_parser = subparsers.add_parser("run", help="Generate one graph or all graphs explicitly.")
    run_parser.add_argument("graph", help="Graph name from `whatsapp-graphs list`, or `all`.")
    run_parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    run_parser.add_argument(
        "--csv-file",
        type=Path,
        default=None,
        help="CSV file to use. Required unless --choose-data-file is passed.",
    )
    run_parser.add_argument(
        "--choose-data-file",
        action="store_true",
        help="Open a file explorer rooted at --data-dir to choose the CSV.",
    )
    run_parser.add_argument("--annotations-dir", type=Path, default=DEFAULT_ANNOTATIONS_DIR)
    run_parser.add_argument("--annotation-file", type=Path, default=None)
    run_parser.add_argument(
        "--choose-annotation-file",
        action="store_true",
        help="Ask whether to use an annotation file, then open a file explorer.",
    )
    run_parser.add_argument("--no-annotation", action="store_true")
    run_parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUTS_DIR)
    run_parser.add_argument("--show", action="store_true")
    run_parser.add_argument("--no-write", action="store_true")
    run_parser.add_argument("--continue-on-error", action="store_true")

    convert_parser = subparsers.add_parser(
        "convert",
        help="Convert raw WhatsApp exports into normalized CSV files with WA-analyzer.",
    )
    convert_parser.add_argument("--raw-data-dir", type=Path, default=DEFAULT_RAW_DATA_DIR)
    convert_parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    convert_parser.add_argument(
        "--device",
        choices=["android", "ios", "old", "csv"],
        default="android",
        help="WA-analyzer parser mode. Use ios for iPhone exports and android for Android exports.",
    )
    convert_parser.add_argument("--datetime-format", default=DEFAULT_DATETIME_FORMAT)
    convert_parser.add_argument("--drop-author", action="append", default=[], dest="drop_authors")
    convert_parser.add_argument("--overwrite", action="store_true")
    convert_parser.add_argument("--analyzer-executable", default="analyzer")

    dashboard_parser = subparsers.add_parser(
        "dashboard",
        help="Open the Streamlit annotation dashboard.",
    )
    dashboard_parser.add_argument("--outputs-dir", type=Path, default=DEFAULT_OUTPUTS_DIR)
    dashboard_parser.add_argument("--annotations-dir", type=Path, default=DEFAULT_ANNOTATIONS_DIR)
    dashboard_parser.add_argument("--exports-dir", type=Path, default=DEFAULT_EXPORTS_DIR)

    return parser


def list_graphs(plot_specs: dict[str, PlotSpec]) -> int:
    """Print all available graph names and descriptions."""
    if not plot_specs:
        print("No graphs were discovered.")
        return 1

    max_name_length = max(len(name) for name in plot_specs)
    for name in sorted(plot_specs):
        plot_spec = plot_specs[name]
        print(f"{name:<{max_name_length}}  {plot_spec.description}")
    return 0


def timestamped_output_path(output_dir: Path, plot_spec: PlotSpec) -> Path:
    """Build a timestamped output filename for one plot."""
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    output_stem = Path(plot_spec.output_filename).stem
    return output_dir / f"{output_stem}_{timestamp}.html"


def write_html(
    plot_spec: PlotSpec,
    context: GraphBuildContext,
    output_path: Path,
    show: bool,
) -> Path:
    """Build one figure, write it as HTML, and optionally open it."""
    figure = plot_spec.build(context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    figure.write_html(output_path)

    if show:
        open_html_file(output_path)

    return output_path


def show_without_writing(plot_spec: PlotSpec, context: GraphBuildContext) -> None:
    """Build one figure and show it without writing a file."""
    figure = plot_spec.build(context)
    figure.show()


def open_html_file(path: Path) -> None:
    """Open an HTML file in the user's default browser."""
    webbrowser.open(path.resolve().as_uri())


def fail(message: str, exit_code: int = 1) -> NoReturn:
    """Print an error message and exit."""
    print(message, file=sys.stderr)
    raise SystemExit(exit_code)


def _selected_plot_specs(graph_name: str, plot_specs: dict[str, PlotSpec]) -> list[PlotSpec]:
    """Resolve a graph name into one or more plot specs."""
    if graph_name == "all":
        return [plot_specs[name] for name in sorted(plot_specs)]
    if graph_name in plot_specs:
        return [plot_specs[graph_name]]

    valid_names = ", ".join([*sorted(plot_specs), "all"])
    fail(f"Unknown graph '{graph_name}'. Valid choices: {valid_names}")


def _resolve_interactive_csv(
    *,
    plot_spec: PlotSpec,
    data_dir: Path,
    csv_file: Path | None,
    choose_data_file: bool,
) -> Path | None:
    """Return a direct CSV override, optionally selected through a file dialog."""
    if not choose_data_file:
        return csv_file

    selected_file = choose_csv_file(data_dir, title=f"Choose CSV file for {plot_spec.name}")
    if selected_file is None:
        message = f"No CSV file selected for {plot_spec.name}."
        raise ValueError(message)
    return selected_file


def _resolve_interactive_annotation(
    *,
    plot_spec: PlotSpec,
    annotations_dir: Path,
    annotation_file: Path | None,
    choose_annotation_file: bool,
    no_annotation: bool,
) -> tuple[Path | None, bool]:
    """Return the selected annotation file and default-annotation behaviour."""
    if no_annotation:
        return None, False

    if annotation_file is not None:
        return annotation_file, False

    if not choose_annotation_file:
        return None, True

    selected_file = choose_optional_annotation_file(
        annotations_dir,
        title=f"Choose annotation file for {plot_spec.name}",
    )
    return selected_file, False


def create_graph(
    *,
    data_dir: Path,
    annotations_dir: Path,
    output_dir: Path,
    show: bool,
    plot_specs: dict[str, PlotSpec],
) -> int:
    """Run the streamlined dataset → plot type → annotation workflow."""
    csv_files = list_csv_files(data_dir)
    if not csv_files:
        print(f"No CSV files found in {data_dir}. Run `whatsapp-graphs convert` first.")
        return 1

    selected_csv = choose_from_menu(
        title="Choose dataset",
        options=csv_files,
        label=lambda path: path.name,
    )
    if selected_csv is None:
        return 1

    sorted_specs = [plot_specs[name] for name in sorted(plot_specs)]
    selected_plot = choose_from_menu(
        title="Choose plot type",
        options=sorted_specs,
        label=lambda spec: f"{spec.name} - {spec.description}",
    )
    if selected_plot is None:
        return 1

    annotation_files = sorted(path for path in annotations_dir.glob("*.json") if path.is_file())
    selected_annotation = choose_from_menu(
        title="Choose annotation",
        options=annotation_files,
        label=lambda path: path.name,
        allow_cancel=True,
        cancel_label="Generate without annotation",
    )

    context = GraphBuildContext(
        data_dir=data_dir,
        csv_file=selected_csv,
        annotations_dir=annotations_dir,
        annotation_file=selected_annotation,
        use_default_annotations=False,
    )
    output_path = write_html(
        selected_plot,
        context,
        timestamped_output_path(output_dir, selected_plot),
        show,
    )
    print(f"Written: {output_path}")
    return 0


def run_graphs(
    graph_name: str,
    data_dir: Path,
    output_dir: Path,
    show: bool,
    no_write: bool,
    continue_on_error: bool,
    plot_specs: dict[str, PlotSpec],
    csv_file: Path | None,
    choose_data_file: bool,
    annotations_dir: Path,
    annotation_file: Path | None,
    choose_annotation_file: bool,
    no_annotation: bool,
) -> int:
    """Generate selected graph files with explicit CLI options."""
    selected_specs = _selected_plot_specs(graph_name, plot_specs)
    failures = 0

    for plot_spec in selected_specs:
        try:
            selected_csv_file = _resolve_interactive_csv(
                plot_spec=plot_spec,
                data_dir=data_dir,
                csv_file=csv_file,
                choose_data_file=choose_data_file,
            )
            selected_annotation_file, use_default_annotations = _resolve_interactive_annotation(
                plot_spec=plot_spec,
                annotations_dir=annotations_dir,
                annotation_file=annotation_file,
                choose_annotation_file=choose_annotation_file,
                no_annotation=no_annotation,
            )
            context = GraphBuildContext(
                data_dir=data_dir,
                csv_file=selected_csv_file,
                annotations_dir=annotations_dir,
                annotation_file=selected_annotation_file,
                use_default_annotations=use_default_annotations,
            )

            if no_write:
                if not show:
                    fail("Use --show when --no-write is enabled; otherwise no graph is produced.")
                show_without_writing(plot_spec, context)
                print(f"Shown: {plot_spec.name}")
            else:
                output_path = write_html(
                    plot_spec,
                    context,
                    timestamped_output_path(output_dir, plot_spec),
                    show,
                )
                print(f"Written: {output_path}")
        except Exception as exc:  # noqa: BLE001 - CLI should report graph failures cleanly.
            failures += 1
            print(f"Failed: {plot_spec.name}: {exc}", file=sys.stderr)
            if not continue_on_error:
                return 1

    return 1 if failures else 0


def show_graph(*, output_dir: Path, exports_dir: Path, file: Path | None, latest: bool) -> int:
    """Open a saved graph from outputs/ or exports/."""
    if file is not None:
        if not file.exists():
            print(f"Graph file does not exist: {file}", file=sys.stderr)
            return 1
        open_html_file(file)
        print(f"Opened: {file}")
        return 0

    graph_files = sorted(
        [*output_dir.glob("*.html"), *exports_dir.glob("*.html")],
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if not graph_files:
        print("No saved graph HTML files found in outputs/ or exports/.")
        return 1

    selected_file = graph_files[0] if latest else choose_from_menu(
        title="Choose graph to show",
        options=graph_files,
        label=lambda path: f"{path.parent.name}/{path.name}",
    )
    if selected_file is None:
        return 1

    open_html_file(selected_file)
    print(f"Opened: {selected_file}")
    return 0


def convert_raw_data(
    *,
    raw_data_dir: Path,
    data_dir: Path,
    device: DeviceType,
    datetime_format: str,
    drop_authors: list[str],
    overwrite: bool,
    analyzer_executable: str,
) -> int:
    """Convert every supported raw WhatsApp export into a normalized CSV."""
    try:
        results = convert_raw_whatsapp_exports(
            raw_data_dir=raw_data_dir,
            data_dir=data_dir,
            device=device,
            datetime_format=datetime_format,
            drop_authors=drop_authors,
            overwrite=overwrite,
            analyzer_executable=analyzer_executable,
        )
    except Exception as exc:  # noqa: BLE001 - CLI should report conversion failures cleanly.
        print(f"Conversion failed: {exc}", file=sys.stderr)
        return 1

    for result in results:
        if result.skipped:
            print(f"Skipped existing output: {result.output_path}")
        else:
            print(f"Converted: {result.source_path} -> {result.output_path} [wa-analyzer]")
    return 0


def launch_dashboard(*, outputs_dir: Path, annotations_dir: Path, exports_dir: Path) -> int:
    """Start the Streamlit dashboard in a subprocess."""
    dashboard_file = Path(__file__).with_name("dashboard.py")
    command = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(dashboard_file),
        "--",
        "--outputs-dir",
        str(outputs_dir),
        "--annotations-dir",
        str(annotations_dir),
        "--exports-dir",
        str(exports_dir),
    ]
    return subprocess.call(command)  # noqa: S603 - command uses the active Python executable.


def main(argv: list[str] | None = None) -> None:
    """Execute the CLI."""
    parser = build_parser()
    args = parser.parse_args(argv)
    plot_specs = get_plot_specs()

    if args.command == "list":
        raise SystemExit(list_graphs(plot_specs))

    if args.command == "create":
        raise SystemExit(
            create_graph(
                data_dir=args.data_dir,
                annotations_dir=args.annotations_dir,
                output_dir=args.output_dir,
                show=args.show,
                plot_specs=plot_specs,
            ),
        )

    if args.command == "show":
        raise SystemExit(
            show_graph(
                output_dir=args.output_dir,
                exports_dir=args.exports_dir,
                file=args.file,
                latest=args.latest,
            ),
        )

    if args.command == "run":
        raise SystemExit(
            run_graphs(
                graph_name=args.graph,
                data_dir=args.data_dir,
                output_dir=args.output_dir,
                show=args.show,
                no_write=args.no_write,
                continue_on_error=args.continue_on_error,
                plot_specs=plot_specs,
                csv_file=args.csv_file,
                choose_data_file=args.choose_data_file,
                annotations_dir=args.annotations_dir,
                annotation_file=args.annotation_file,
                choose_annotation_file=args.choose_annotation_file,
                no_annotation=args.no_annotation,
            ),
        )

    if args.command == "convert":
        raise SystemExit(
            convert_raw_data(
                raw_data_dir=args.raw_data_dir,
                data_dir=args.data_dir,
                device=cast(DeviceType, args.device),
                datetime_format=args.datetime_format,
                drop_authors=args.drop_authors,
                overwrite=args.overwrite,
                analyzer_executable=args.analyzer_executable,
            ),
        )

    if args.command == "dashboard":
        raise SystemExit(
            launch_dashboard(
                outputs_dir=args.outputs_dir,
                annotations_dir=args.annotations_dir,
                exports_dir=args.exports_dir,
            ),
        )

    parser.error(f"Unsupported command: {args.command}")
