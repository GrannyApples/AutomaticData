from pipeline.silver.mapping import map_columns

RETAIL_EXPECTED = {
    "Invoice": "invoice_id", "StockCode": "product_code",
    "Description": "product_name", "Quantity": "quantity",
    "InvoiceDate": "order_timestamp", "Price": "unit_price",
    "Customer ID": "customer_id", "Country": "country",
}
RETAIL_COLS = list(RETAIL_EXPECTED)
RETAIL_FIELDS = set(RETAIL_EXPECTED.values())


def missing_retail(result):
    """The model has more fields than the retail file; only the retail ones are checked here."""
    return [f for f in result["missing"] if f in RETAIL_FIELDS]


def test_control_source_maps_exactly(schema):
    result = map_columns(RETAIL_COLS, schema)
    assert result["mapped"] == RETAIL_EXPECTED
    assert result["suggested"] == {} and result["flagged"] == [] and missing_retail(result) == []


def test_schema_drift_is_suggested_and_unknown_is_flagged(schema):
    drifted = [("price_sek" if c == "Price" else c) for c in RETAIL_COLS] + ["Discount"]
    result = map_columns(drifted, schema)

    assert list(result["suggested"]) == ["price_sek"]
    assert result["suggested"]["price_sek"]["target"] == "unit_price"
    assert result["flagged"] == ["Discount"]
    assert missing_retail(result) == ["unit_price"]
    total = len(result["mapped"]) + len(result["suggested"]) + len(result["flagged"])
    assert total == len(drifted), "En kolumn försvann"


def test_lookalike_columns_are_not_suggested(schema):
    assert map_columns(["Customer Email", "Unit Cost", "Warehouse"], schema)["suggested"] == {}


def test_webshop_mapping_precision_and_no_regression(make_webshop, schema):
    rows, truth = make_webshop()
    columns = list(rows[0])
    result = map_columns(columns, schema)

    applied = {**result["mapped"], **{c: s["target"] for c, s in result["suggested"].items()}}
    wrong = {c: t for c, t in applied.items() if truth[c] != t}

    assert not wrong, f"Fel mappning: {wrong}"              # precision ska vara 100 %
    assert len(applied) >= 4                                  # recall får inte försämras (baslinje 4/8)
    extras = [c for c, field in truth.items() if field is None]
    assert all(c in result["flagged"] for c in extras)
    assert len(applied) + len(result["flagged"]) == len(columns)