from whatsapp_graphs.core.text import (
    clean_message_basic,
    clean_message_stylometry,
    count_actual_links,
    count_link_message,
    detect_media_type,
)


def test_count_actual_links_counts_multiple_urls() -> None:
    assert count_actual_links("See https://example.com and www.example.org") == 2


def test_count_link_message_is_binary() -> None:
    assert count_link_message("See https://example.com and www.example.org") == 1
    assert count_link_message("No link here") == 0


def test_basic_cleaning_removes_media_markers() -> None:
    assert clean_message_basic("hello   <Media omitted>  world") == "hello world"


def test_stylometry_cleaning_removes_urls() -> None:
    assert clean_message_stylometry("hello https://example.com world") == "hello world"


def test_detect_media_type_uses_configured_keywords() -> None:
    media_keywords = {"Image": "image omitted", "Sticker": "sticker omitted"}
    assert detect_media_type("<image omitted>", media_keywords) == "Image"
    assert detect_media_type("plain text", media_keywords) is None
