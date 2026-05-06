"""Small terminal-menu helpers for the interactive CLI workflow."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

T = TypeVar("T")


def choose_from_menu(
    *,
    title: str,
    options: Sequence[T],
    label: Callable[[T], str],
    allow_cancel: bool = False,
    cancel_label: str = "Cancel",
) -> T | None:
    """Ask the user to select one item from a numbered terminal menu.

    The function intentionally avoids external prompt libraries so the project
    stays simple and works in a standard PowerShell session.
    """
    if not options and not allow_cancel:
        message = f"No options available for menu: {title}"
        raise ValueError(message)

    print(f"\n{title}")
    print("-" * len(title))

    for index, option in enumerate(options, start=1):
        print(f"{index}. {label(option)}")

    cancel_index = len(options) + 1
    if allow_cancel:
        print(f"{cancel_index}. {cancel_label}")

    while True:
        raw_value = input("Select a number: ").strip()
        if not raw_value.isdigit():
            print("Please enter a number from the menu.")
            continue

        selected_index = int(raw_value)
        if 1 <= selected_index <= len(options):
            return options[selected_index - 1]
        if allow_cancel and selected_index == cancel_index:
            return None

        upper_bound = cancel_index if allow_cancel else len(options)
        print(f"Please choose a number between 1 and {upper_bound}.")
