from pathlib import Path

from whatsapp_graphs.conversion import (
    build_wa_analyzer_config,
    discover_raw_exports,
    safe_output_stem,
)


def test_safe_output_stem_replaces_spaces_and_symbols() -> None:
    assert safe_output_stem(Path("Couple chat export!.txt")) == "Couple_chat_export"


def test_discover_raw_exports_ignores_hidden_files(tmp_path: Path) -> None:
    (tmp_path / ".gitkeep").write_text("")
    (tmp_path / "chat.txt").write_text("raw chat")
    (tmp_path / "archive.zip").write_text("not a real zip, discovery only")
    (tmp_path / "notes.md").write_text("ignore")

    assert [path.name for path in discover_raw_exports(tmp_path)] == [
        "archive.zip",
        "chat.txt",
    ]


def test_build_wa_analyzer_config_contains_required_fields(tmp_path: Path) -> None:
    config = build_wa_analyzer_config(
        raw_dir=tmp_path / "raw data",
        processed_dir=tmp_path / "data",
        input_file=Path("_chat.txt"),
        datetime_format="%d/%m/%Y, %H:%M:%S",
        drop_authors=["System"],
    )

    assert 'input = "_chat.txt"' in config
    assert 'datetime_format = "%d/%m/%Y, %H:%M:%S"' in config
    assert 'drop_authors = ["System"]' in config
