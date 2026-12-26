import duckdb
import pandas as pd

from pipeline.gold.conform import SilverSource, conform_sources
from pipeline.registry import build_model_schema
from pipeline.sqlfiles import read_sql

# Run order.  Filename in sql/gold/ is the same as tablename, and every file is a pure SELECT.
TABLES = ["dim_date", "dim_product", "dim_customer", "dim_country", "fact_order_line"]

# Fact tabells key -> dimension, for report above 'Unknown'-rows.
UNKNOWN_KEYS = {"date_key": "dim_date", "product_key": "dim_product",
                "customer_key": "dim_customer", "country_key": "dim_country"}


def build_gold_tables(sources: list[SilverSource], schema: dict | None = None):
    """
    Core: Silver tabel in, star schema out(dict in df) plus a report.
    No rows are allowed to disappear and no keys are allowed to be missing dimensional rows,
    Otherwise Run is stopped.
    """
    schema = build_model_schema(model) if schema is None else schema
    sources = sorted(sources, key=lambda s: s.name)
    if len({s.name for s in sources}) != len(sources):
        raise ValueError("Two sources have the same name")

    con = duckdb.connect()
    con.register("lines", conform_sources(sources, schema))
    con.register("dim_source", pd.DataFrame({
        "source_key": range(1, len(sources) + 1),
        "source_name": [s.name for s in sources],
        "source_sha256": [s.sha256 for s in sources],
    }))
    for name in TABLES:
        con.sql(read_sql("gold", name)).create(name)

    tables = {name: con.table(name).df() for name in (*TABLES, "dim_source")}

    rows_in = sum(len(s.df) for s in sources)
    rows_out = len(tables["fact_order_line"])
    if rows_out != rows_in:
        raise ValueError(f"Rows dissapeared in Gold: {rows_in} in, {rows_out} out")

    orphans = con.sql(read_sql("gold", "checks", "orphan_keys")).df()
    broken = orphans[orphans["orphans"] > 0]
    if not broken.empty:
        raise ValueError(f"Fact row missing dimensions: {broken.to_dict('records')}")

    fact = tables["fact_order_line"]
    report = {
        "rows": {name: len(df) for name, df in tables.items()},
        "fact_rows_per_source": {s.name: len(s.df) for s in sources},
        "unknown_members": {dim: int((fact[key] == 0).sum()) for key, dim in UNKNOWN_KEYS.items()},
    }
    con.close()
    return tables, report