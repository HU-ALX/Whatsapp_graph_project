from whatsapp_graphs.core.time_bins import make_bin_label, ordered_hours_from_start


def test_make_bin_label_wraps_midnight() -> None:
    assert make_bin_label(23, 1) == "23:00–00:00"


def test_ordered_hours_from_start() -> None:
    assert ordered_hours_from_start(22, 2) == [22, 0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20]
