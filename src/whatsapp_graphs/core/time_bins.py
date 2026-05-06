"""Helpers for hour bins and analytical-day ordering."""

from __future__ import annotations


def make_bin_label(start_hour: int, bin_hours: int = 1) -> str:
    """Format a time-bin label such as `00:00–01:00`."""
    end_hour = (start_hour + bin_hours) % 24
    return f"{start_hour:02d}:00–{end_hour:02d}:00"


def ordered_hours_from_start(day_start_hour: int, bin_hours: int = 1) -> list[int]:
    """Return hour bins ordered from a custom analytical-day start."""
    return [*range(day_start_hour, 24, bin_hours), *range(0, day_start_hour, bin_hours)]
