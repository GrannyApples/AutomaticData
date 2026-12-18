import numpy as np
import pandas as pd
import pytest

from pipeline.silver.parsing import apply_types

SCHEMA = {
    "quantity": {"type": "int"},
    "unit_price": {"type": "float"},
    "order_timestamp": {"type": "timestamp"},
    "customer_id": {"type": "id"},
    "product_name": {"type": "text"},
}


def test_values_are_typed_and_failures_are_flagged_not_dropped():
    df = pd.DataFrame({
        "quantity": ["3", "x", "5", None, "2.5"],
        "unit_price": ["1.5", "abc", None, "2", "12,5"],
        "order_timestamp": ["2024-01-01", "not a date", None, "2024-02-03 10:00", "2024-03-01"],
        "customer_id": [13085.0, np.nan, 14000.0, 15000.0, 16000.0],
        "product_name": ["a", "b", None, "d", "e"],
    })

    typed, report = apply_types(df, SCHEMA)

    assert len(typed) == len(df)                                    # inga rader försvann
    assert str(typed["quantity"].dtype) == "Int64"
    assert str(typed["unit_price"].dtype) == "Float64"
    assert pd.api.types.is_datetime64_any_dtype(typed["order_timestamp"])

    assert report["quantity"]["parse_failures"] == 2                # "x" och "2.5"
    assert report["quantity"]["failed_rows"] == [1, 4]
    assert report["unit_price"]["parse_failures"] == 2              # "abc" och "12,5"
    assert report["order_timestamp"]["parse_failures"] == 1         # "not a date"
    assert report["customer_id"]["parse_failures"] == 0
    assert report["product_name"]["parse_failures"] == 0

    assert typed["customer_id"].iloc[0] == "13085"                  # inte "13085.0"
    assert typed["customer_id"].isna().sum() == 1                   # null förblev null
    assert typed["product_name"].isna().sum() == 1


def test_only_mapped_fields_are_typed_and_other_columns_are_left_alone():
    df = pd.DataFrame({"quantity": ["1"], "Discount": ["0.1"]})
    typed, report = apply_types(df, SCHEMA)

    assert list(report) == ["quantity"]
    assert typed["Discount"].tolist() == ["0.1"]


def test_unknown_type_in_registry_is_refused():
    with pytest.raises(ValueError, match="Okänd typ"):
        apply_types(pd.DataFrame({"quantity": [1]}), {"quantity": {"type": "decimal"}})