"""Convert raw WhatsApp exports by delegating to WA-analyzer.

This module intentionally does not parse WhatsApp exports itself. The project
uses WA-analyzer as the single conversion backend and only adds project-specific
file discovery, temporary configuration, and output naming around it.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence

DeviceType = Literal["android", "ios", "old", "csv"]
SUPPORTED_RAW_SUFFIXES = frozenset({".txt", ".zip", ".csv"})
DEFAULT_DATETIME_FORMAT = "%d/%m/%Y, %H:%M:%S"


@dataclass(frozen=True)
class ConversionResult:
    """Result of processing one raw WhatsApp export."""

    source_path: Path
    output_path: Path
    skipped: bool = False


@dataclass(frozen=True)
class AnalyzerRunResult:
    """Raw result returned by one WA-analyzer run."""

    csv_bytes: bytes
    stdout: str = ""
    stderr: str = ""


def discover_raw_exports(raw_data_dir: Path) -> list[Path]:
    """Return supported raw WhatsApp export files in deterministic order.

    Hidden files and marker files such as ``.gitkeep`` are ignored. The function
    accepts plain text exports, zipped WhatsApp exports, and CSV-like raw exports
    supported by WA-analyzer.
    """
    if not raw_data_dir.exists():
        raise FileNotFoundError(f"Raw data folder does not exist: {raw_data_dir}")
    if not raw_data_dir.is_dir():
        raise NotADirectoryError(f"Raw data path is not a folder: {raw_data_dir}")

    return sorted(
        path
        for path in raw_data_dir.iterdir()
        if path.is_file()
        and not path.name.startswith(".")
        and path.suffix.lower() in SUPPORTED_RAW_SUFFIXES
    )


def safe_output_stem(raw_file: Path) -> str:
    """Create a filesystem-safe CSV stem from a raw export name."""
    stem = raw_file.stem.strip() or "whatsapp"
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem)
    return stem.strip("._-") or "whatsapp"


def build_wa_analyzer_config(
    *,
    raw_dir: Path,
    processed_dir: Path,
    input_file: Path,
    datetime_format: str,
    drop_authors: Sequence[str],
) -> str:
    """Build the minimal ``config.toml`` expected by WA-analyzer.

    WA-analyzer reads ``config.toml`` from the current working directory. The
    fields mirror the public example config from the WA-analyzer repository.
    """
    drop_authors_toml = ", ".join(json.dumps(author) for author in drop_authors)
    return "\n".join(
        [
            f"raw = {json.dumps(str(raw_dir))}",
            f"processed = {json.dumps(str(processed_dir))}",
            f"input = {json.dumps(input_file.name)}",
            'current = ""',
            'inputpath = ""',
            f"datetime_format = {json.dumps(datetime_format)}",
            f"drop_authors = [{drop_authors_toml}]",
            "",
        ]
    )


def prepare_analyzer_input(raw_file: Path, work_dir: Path) -> tuple[Path, Path]:
    """Prepare the raw input path for WA-analyzer.

    Plain text and CSV files can be referenced directly. Zip exports are unpacked
    into the temporary working directory and the first chat text file is selected,
    with ``_chat.txt`` preferred when present.
    """
    if raw_file.suffix.lower() != ".zip":
        return raw_file.parent, raw_file

    extract_dir = work_dir / f"extracted_{safe_output_stem(raw_file)}"
    extract_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(raw_file) as archive:
        members = [member for member in archive.namelist() if member.lower().endswith(".txt")]
        if not members:
            raise ValueError(f"Zip export contains no .txt chat file: {raw_file}")

        preferred_member = next(
            (member for member in members if Path(member).name == "_chat.txt"),
            members[0],
        )
        extracted_name = Path(preferred_member).name
        extracted_path = extract_dir / extracted_name
        with archive.open(preferred_member) as source, extracted_path.open("wb") as target:
            shutil.copyfileobj(source, target)

    return extract_dir, extracted_path


def run_wa_analyzer(
    *,
    raw_file: Path,
    device: DeviceType,
    datetime_format: str,
    drop_authors: Sequence[str],
    analyzer_executable: str,
) -> AnalyzerRunResult:
    """Run WA-analyzer for a single raw WhatsApp export."""
    with tempfile.TemporaryDirectory(prefix="whatsapp_graphs_convert_") as temporary_dir:
        work_dir = Path(temporary_dir)
        processed_dir = work_dir / "processed"
        processed_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "logs").mkdir(parents=True, exist_ok=True)

        analyzer_raw_dir, analyzer_input_file = prepare_analyzer_input(raw_file, work_dir)
        config_text = build_wa_analyzer_config(
            raw_dir=analyzer_raw_dir.resolve(),
            processed_dir=processed_dir.resolve(),
            input_file=analyzer_input_file,
            datetime_format=datetime_format,
            drop_authors=drop_authors,
        )
        (work_dir / "config.toml").write_text(config_text, encoding="utf-8")

        command = [analyzer_executable, "--device", device]
        try:
            completed_process = subprocess.run(  # noqa: S603
                command,
                cwd=work_dir,
                text=True,
                capture_output=True,
                check=False,
            )
        except FileNotFoundError as exc:
            raise RuntimeError(
                "Could not find the WA-analyzer command 'analyzer'. "
                "Run `uv sync --dev` again so the wa-analyzer dependency is installed."
            ) from exc

        if completed_process.returncode != 0:
            raise RuntimeError(
                "WA-analyzer failed for "
                f"{raw_file.name} with exit code {completed_process.returncode}.\n"
                f"STDOUT:\n{completed_process.stdout}\n"
                f"STDERR:\n{completed_process.stderr}"
            )

        generated_files = sorted(processed_dir.glob("*.csv"), key=lambda path: path.stat().st_mtime)
        if not generated_files:
            raise RuntimeError(
                f"WA-analyzer finished without creating a CSV file for {raw_file.name}."
            )

        temporary_output = generated_files[-1]
        return AnalyzerRunResult(
            csv_bytes=temporary_output.read_bytes(),
            stdout=completed_process.stdout,
            stderr=completed_process.stderr,
        )


def convert_raw_whatsapp_exports(
    *,
    raw_data_dir: Path,
    data_dir: Path,
    device: DeviceType = "android",
    datetime_format: str = DEFAULT_DATETIME_FORMAT,
    drop_authors: Sequence[str] = (),
    overwrite: bool = False,
    analyzer_executable: str = "analyzer",
) -> list[ConversionResult]:
    """Convert all raw WhatsApp exports from ``raw_data_dir`` into ``data_dir``.

    The output filename is derived from the raw export filename. For example,
    ``raw data/my_chat.txt`` becomes ``data/my_chat.csv``. Existing output
    files are protected by default; pass ``overwrite=True`` to replace them.
    """
    raw_files = discover_raw_exports(raw_data_dir)
    if not raw_files:
        supported = ", ".join(sorted(SUPPORTED_RAW_SUFFIXES))
        raise FileNotFoundError(
            f"No raw WhatsApp exports found in {raw_data_dir}. "
            f"Supported extensions: {supported}."
        )

    data_dir.mkdir(parents=True, exist_ok=True)
    results: list[ConversionResult] = []

    for raw_file in raw_files:
        output_path = data_dir / f"{safe_output_stem(raw_file)}.csv"
        if output_path.exists() and not overwrite:
            # Batch conversion should be resumable. Existing CSVs are skipped so
            # newly added raw exports can still be converted in the same folder.
            results.append(
                ConversionResult(source_path=raw_file, output_path=output_path, skipped=True),
            )
            continue

        converter_result = run_wa_analyzer(
            raw_file=raw_file,
            device=device,
            datetime_format=datetime_format,
            drop_authors=drop_authors,
            analyzer_executable=analyzer_executable,
        )
        output_path.write_bytes(converter_result.csv_bytes)
        results.append(ConversionResult(source_path=raw_file, output_path=output_path))

    return results
