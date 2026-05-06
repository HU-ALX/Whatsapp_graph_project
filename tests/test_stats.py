import pandas as pd

from whatsapp_graphs.core.stats import build_unit_histogram, normalize_count_column


def test_build_unit_histogram_uses_integer_bins() -> None:
    histogram = build_unit_histogram(pd.Series([0.2, 1.1, 1.9]))
    assert histogram["bin"].tolist() == [0, 1, 2]
    assert histogram["count"].tolist() == [1.0, 2.0, 0.0]


def test_normalize_count_column_preserves_sum_one() -> None:
    dataframe = pd.DataFrame({"count": [1.0, 3.0]})
    normalized = normalize_count_column(dataframe)
    assert normalized["count"].tolist() == [0.25, 0.75]
