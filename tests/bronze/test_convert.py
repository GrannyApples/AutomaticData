import io

import pandas as pd
import pytest

from pipeline.bronze.convert import convert_to_parquet, xlsx_bytes_to_parquet_depricated
from pipeline.bronze.sources import extract_from_zip
from testdata.generate import build_delivery


def test_messy_source_survives_conversion_without_loss(make_webshop):
    rows, _ = make_webshop()
    xlsx = extract_from_zip(build_delivery(rows, "webshop.xlsx"), "webshop.xlsx")

    parquet, meta = xlsx_bytes_to_parquet_depricated(xlsx)
    df = pd.read_parquet(io.BytesIO(parquet))
#nan check on name, null check, mixed ID types
    assert meta["rows_in"] == meta["rows_out"] == len(df) == len(rows)
    assert "Order No" in meta["cast_to_str"]
    assert df["Prod. Name"].isna().sum() > 0
    assert not (df["Prod. Name"] == "nan").any()


def test_unsupported_format_is_refused_clearly():
    with pytest.raises(ValueError, match="support"):
        convert_to_parquet("data.pdf", b"%PDF")