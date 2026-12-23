import duckdb
import pandas as pd

from pipeline.gold.conform import SilverSource, conform_sources
from pipeline.registry import load_schema
from pipeline.sqlfiles import read_sql

# Körordning. Filnamnet i sql/gold/ är samma som tabellnamnet, och varje fil är en ren SELECT.
TABLES = ["dim_date", "dim_product", "dim_customer", "dim_country", "fact_order_line"]

# Faktatabellens nyckel -> dimension, för rapporten över 'Unknown'-rader.
UNKNOWN_KEYS = {"date_key": "dim_date", "product_key": "dim_product",
                "customer_key": "dim_customer", "country_key": "dim_country"}


def build_gold_tables(sources: list[SilverSource], schema: dict | None = None):
    """
    Ren kärna: Silver-tabeller in, stjärnschema ut (dict av DataFrames) plus en rapport.
    Ingen rad får försvinna och inga nycklar får sakna dimensionsrad, annars stoppas körningen.
    """
    schema = schema or load_schema()
    sources = sorted(sources, key=lambda s: s.name)
    if len({s.name for s in sources}) != len(sources):
        raise ValueError("Två källor har samma namn")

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
        raise ValueError(f"Rader försvann i Gold: {rows_in} in, {rows_out} ut")

    orphans = con.sql(read_sql("gold", "checks", "orphan_keys")).df()
    broken = orphans[orphans["orphans"] > 0]
    if not broken.empty:
        raise ValueError(f"Faktarader saknar dimensionsrad: {broken.to_dict('records')}")

    fact = tables["fact_order_line"]
    report = {
        "rows": {name: len(df) for name, df in tables.items()},
        "fact_rows_per_source": {s.name: len(s.df) for s in sources},
        "unknown_members": {dim: int((fact[key] == 0).sum()) for key, dim in UNKNOWN_KEYS.items()},
    }
    con.close()
    return tables, report