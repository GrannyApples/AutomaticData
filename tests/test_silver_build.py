import pandas as pd
import json
from pipeline.bronze import BronzeStore
from testdata.generate import generated_source
from pipeline.approvals import approve, load_approvals
from pipeline.silver_build import to_silver, build_silver


def test_silver_keeps_everything_and_adds_lineage(make_webshop):
    rows, _ = make_webshop()
    df = pd.DataFrame(rows)

    silver, report = to_silver(df, "webshop", "abc123")

    assert len(silver) == len(df) == report["rows_in"] == report["rows_out"]
    assert silver.shape[1] == df.shape[1] + 1                  # alla kolumner kvar + _bronze_row
    assert list(silver["_bronze_row"]) == list(range(len(df)))
    assert report["source_sha256"] == "abc123"

    assert "quantity" in silver.columns and "qty" not in silver.columns   # exakt träff döptes om
    for col in report["pending_suggestions"] + report["unmapped"]:
        assert col in silver.columns                                      # inget tappades
    assert silver["quantity"].equals(df["qty"])                           # värdena är orörda


def test_approved_mapping_is_applied_in_silver(make_webshop, tmp_path):
    path = tmp_path / "approvals.json"
    df = pd.DataFrame(make_webshop()[0])

    silver, report = to_silver(df, "webshop", "abc123")
    assert "price_each" in report["pending_suggestions"]
    assert "unit_price" not in silver.columns

    approve("price_each", "unit_price", source="webshop", path=path)
    silver, report = to_silver(df, "webshop", "abc123", approvals=load_approvals(path))

    assert "unit_price" in silver.columns and "price_each" not in silver.columns
    assert report["from_memory"] == ["price_each"]
    assert silver["unit_price"].equals(df["price_each"])


def test_generated_source_runs_the_whole_chain_offline(make_webshop, tmp_path):
    rows, _ = make_webshop()
    store = BronzeStore(tmp_path / "bronze")

    report = build_silver(generated_source("webshop", rows), store, out_dir=tmp_path / "silver")

    silver = pd.read_parquet(tmp_path / "silver" / "webshop.parquet")
    saved = json.loads((tmp_path / "silver" / "webshop.silver.json").read_text(encoding="utf-8"))

    assert len(silver) == len(rows) == report["rows_out"]
    assert saved["source_sha256"] == store.meta("webshop")["sha256"]    # lineage hela vägen
    assert "quantity" in silver.columns and "_bronze_row" in silver.columns