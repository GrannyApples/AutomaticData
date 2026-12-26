import pandas as pd
import json
from pipeline.bronze.build import BronzeStore
from testdata.generate import generated_source, WEBSHOP_EXTRAS
from pipeline.silver.approvals import approve, load_approvals
from pipeline.silver.build import to_silver, build_silver

def test_silver_keeps_everything_and_adds_lineage(make_webshop):
    rows, _ = make_webshop()
    df = pd.DataFrame(rows)

    silver, report = to_silver(df, "webshop", "abc123", model="sales")

    assert len(silver) == len(df) == report["rows_in"] == report["rows_out"]
    assert silver.shape[1] == df.shape[1] + 1                  # alla kolumner kvar + _bronze_row
    assert list(silver["_bronze_row"]) == list(range(len(df)))
    assert report["source_sha256"] == "abc123"

    assert "quantity" in silver.columns and "qty" not in silver.columns   # exakt träff döptes om
    for col in report["pending_suggestions"] + report["unmapped"]:
        assert col in silver.columns                                      # inget tappades
    assert silver["quantity"].astype("int64").equals(df["qty"])                           # värdena är orörda


def test_approved_mapping_is_applied_in_silver(make_webshop, tmp_path):
    path = tmp_path / "approvals.json"
    df = pd.DataFrame(make_webshop()[0])

    silver, report = to_silver(df, "webshop", "abc123", model="sales")
    assert "price_each" in report["pending_suggestions"]
    assert "unit_price" not in silver.columns

    approve("price_each", "unit_price", source="webshop", path=path)
    silver, report = to_silver(df, "webshop", "abc123", model="sales", approvals=load_approvals(path))

    assert "unit_price" in silver.columns and "price_each" not in silver.columns
    assert report["from_memory"] == ["price_each"]
    assert silver["unit_price"].astype("float64").equals(df["price_each"])


def test_generated_source_runs_the_whole_chain_offline(make_webshop, tmp_path):
    rows, _ = make_webshop()
    store = BronzeStore(tmp_path / "bronze")

    report = build_silver(generated_source("webshop", rows), store, model="sales", out_dir=tmp_path / "silver")

    silver = pd.read_parquet(tmp_path / "silver" / "webshop.parquet")
    saved = json.loads((tmp_path / "silver" / "webshop.silver.json").read_text(encoding="utf-8"))

    assert len(silver) == len(rows) == report["rows_out"]
    assert saved["source_sha256"] == store.meta("webshop")["sha256"]    # lineage hela vägen
    assert "quantity" in silver.columns and "_bronze_row" in silver.columns

def test_build_silver_uses_the_schema_it_is_given(make_webshop, tmp_path):
    rows, _ = make_webshop()
    schema = {"quantity": {"type": "text", "synonyms": ["qty"]}}          # annat register än standard

    build_silver(
        generated_source("webshop", rows),
        BronzeStore(tmp_path / "bronze"),
        model="sales",
        out_dir=tmp_path / "silver",
        schema=schema,
    )
    silver = pd.read_parquet(tmp_path / "silver" / "webshop.parquet")

    assert "quantity" in silver.columns and "qty" not in silver.columns   # bara quantity finns i schemat
    assert pd.api.types.is_string_dtype(silver["quantity"])               # typad enligt det schemat
    assert "Order No" in silver.columns                                   # övriga fält mappades inte

def test_full_chain_types_every_field_and_reports_quality(make_webshop, tmp_path):
    rows, truth = make_webshop()
    path = tmp_path / "approvals.json"
    for column, field in truth.items():
        if field:
            approve(column, field, source="webshop", path=path)

    report = build_silver(
        generated_source("webshop", rows),
        BronzeStore(tmp_path / "bronze"),
        model="sales",
        out_dir=tmp_path / "silver",
        approvals=load_approvals(path),
    )
    silver = pd.read_parquet(tmp_path / "silver" / "webshop.parquet")      # typerna överlever Parquet

    assert report["pending_suggestions"] == []
    assert sorted(report["unmapped"]) == sorted(WEBSHOP_EXTRAS)
    assert all(t["parse_failures"] == 0 for t in report["types"].values())

    assert str(silver["quantity"].dtype) == "Int64"
    assert str(silver["unit_price"].dtype) == "Float64"
    assert pd.api.types.is_datetime64_any_dtype(silver["order_timestamp"])
    assert not silver["customer_id"].dropna().str.contains(r"\.").any()    # inga '13085.0'

    quality = report["quality"]
    assert quality["duplicate_rows"] == 5                                   # de 5 som make_source la in
    assert quality["fields"]["customer_id"]["nulls"] == sum(r["Kund-ID"] is None for r in rows)
    assert quality["fields"]["quantity"]["non_positive"] == 0