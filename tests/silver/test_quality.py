import pandas as pd

from pipeline.silver.quality import quality_report

SCHEMA = {
    "quantity": {"type": "int", "positive": True},
    "product_name": {"type": "text"},
}


def test_quality_report_counts_nulls_duplicates_and_rule_violations():
    df = pd.DataFrame({
        "_bronze_row": [0, 1, 2, 3],
        "quantity": pd.array([1, -2, 0, 1], dtype="Int64"),
        "product_name": pd.array(["a", None, "c", "a"], dtype="string"),
    })

    report = quality_report(df, SCHEMA)

    assert report["rows"] == 4
    assert report["duplicate_rows"] == 1                 # rad 3 = rad 0, _bronze_row räknas inte
    assert report["fields"]["quantity"]["non_positive"] == 2
    assert report["fields"]["product_name"]["nulls"] == 1
    assert report["fields"]["product_name"]["null_rate"] == 0.25
    assert len(df) == 4                                  # mätningen ändrar ingenting


def test_empty_table_gives_valid_numbers_not_nan():
    df = pd.DataFrame({"quantity": pd.array([], dtype="Int64")})
    assert quality_report(df, SCHEMA)["fields"]["quantity"]["null_rate"] == 0.0