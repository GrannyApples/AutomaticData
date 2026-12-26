import io
import json
from datetime import datetime, timezone

import pandas as pd

from pipeline.bronze.build import build_bronze
from pipeline.parquet import dataframe_to_parquet_bytes
from pipeline.paths import DATA_DIR
from pipeline.registry import build_model_schema, load_registry, resolve_model
from pipeline.silver.mapping import apply_mapping, map_columns
from pipeline.silver.quality import quality_report
from pipeline.silver.parsing import apply_types

SILVER_DIR = DATA_DIR / "silver"


def to_silver(df, source_name, source_sha256,model, approvals=None, schema=None):
    """
    Pure Core without disc access: bronze table in, silver table and report out.
    Exakt hit and previous accepted choices renamed.
    Suggestions and unknowed columns is kept, bronze_row points back to row in bronze
    """
    registry = load_registry()
    resolve_model(model, registry)
    schema = build_model_schema(model, registry) if schema is None else schema
    approvals = {} if approvals is None else approvals
    result = map_columns(list(df.columns), schema=schema, approvals=approvals)
    renamed, apply_report = apply_mapping(df, result, schema=schema)
    silver, type_report = apply_types(renamed, schema)
    silver.insert(0, "_bronze_row", range(len(silver)))

    report = {
        **apply_report,
        "source": source_name,
        "source_sha256": source_sha256,
        "built_at": datetime.now(timezone.utc).isoformat(),
        "missing": result["missing"],
        "ambiguous": result["ambiguous"],
        "from_memory": result["from_memory"],
        "types": type_report,
        "quality": quality_report(silver, schema),
    }
    return silver, report


def build_silver(
    source, store, model, out_dir=SILVER_DIR, approvals=None, schema=None
) -> dict:
    """Bronze -> Silver for a source. approvals=None means no memory (call sends to load_approvals())."""
    parquet, bronze_meta = build_bronze(source, store)
    df = pd.read_parquet(io.BytesIO(parquet))
    silver, report = to_silver(df, source.name, bronze_meta["sha256"], model=model, approvals=approvals, schema=schema)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{source.name}.parquet").write_bytes(dataframe_to_parquet_bytes(silver))
    (out_dir / f"{source.name}.silver.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report