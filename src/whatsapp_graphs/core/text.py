"""Text normalization, link detection, and media detection helpers."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping

URL_PATTERN = re.compile(r"(https?://[^\s]+|www\.[^\s]+)", flags=re.IGNORECASE)

MEDIA_PATTERN = re.compile(
    r"(?i)"
    r"(?:<\s*media omitted\s*>)|"
    r"(?:sticker omitted)|"
    r"(?:image omitted)|"
    r"(?:video omitted)|"
    r"(?:audio omitted)|"
    r"(?:gif omitted)|"
    r"(?:document omitted)",
)

WHATSAPP_HEADER_PATTERN = re.compile(
    r"""
    \[\s*
    \d{1,2} [/\-.] \d{1,2} [/\-.] \d{2,4}
    \s*,\s*
    \d{1,2} : \d{2} (?: : \d{2} )?
    (?: \s* [APap][Mm] )?
    \s*\]
    \s*
    [^:\n]{1,80}?
    :
    """,
    flags=re.VERBOSE,
)

ISO_TIMESTAMP_PATTERN = re.compile(
    r"""
    \b
    \d{4}-\d{2}-\d{2}
    [ T]
    \d{2}:\d{2}:\d{2}
    (?:Z|[+-]\d{2}:\d{2})?
    \b
    """,
    flags=re.VERBOSE,
)

DATE_TIME_FRAGMENT_PATTERN = re.compile(
    r"""
    \b
    \d{1,2} [/\-.] \d{1,2} [/\-.] \d{2,4}
    \s*,?\s*
    \d{1,2}:\d{2}(?::\d{2})?
    (?:\s*[APap][Mm])?
    \b
    """,
    flags=re.VERBOSE,
)


def remove_unicode_format_chars(text: str) -> str:
    """Remove invisible Unicode format characters that distort character n-grams."""
    return "".join(character for character in str(text) if unicodedata.category(character) != "Cf")


def normalize_whitespace(text: str) -> str:
    """Collapse repeated whitespace and trim the result."""
    return re.sub(r"\s+", " ", str(text)).strip()


def clean_message_basic(text: str) -> str:
    """Lightly clean a message for counting tasks."""
    return normalize_whitespace(MEDIA_PATTERN.sub(" ", str(text)))


def clean_message_stylometry(text: str) -> str:
    """Strongly clean a message before character n-gram stylometry."""
    cleaned_text = remove_unicode_format_chars(str(text))
    cleaned_text = URL_PATTERN.sub(" ", cleaned_text)
    cleaned_text = MEDIA_PATTERN.sub(" ", cleaned_text)
    cleaned_text = WHATSAPP_HEADER_PATTERN.sub(" ", cleaned_text)
    cleaned_text = ISO_TIMESTAMP_PATTERN.sub(" ", cleaned_text)
    cleaned_text = DATE_TIME_FRAGMENT_PATTERN.sub(" ", cleaned_text)
    return normalize_whitespace(cleaned_text)


def count_actual_links(text: str) -> int:
    """Count all URLs in a message."""
    return len(URL_PATTERN.findall(str(text)))


def count_link_message(text: str) -> int:
    """Return 1 when a message contains at least one URL, otherwise 0."""
    return int(bool(URL_PATTERN.search(str(text))))


def detect_media_type(message: str, media_keywords: Mapping[str, str]) -> str | None:
    """Map a message to a media label by checking configured keywords."""
    message_lower = str(message).lower()
    for media_name, keyword in media_keywords.items():
        if keyword.lower() in message_lower:
            return media_name
    return None
