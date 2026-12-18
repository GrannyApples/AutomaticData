import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from pipeline.bronze.build import build_bronze
from pipeline.bronze.store import BronzeStore
from pipeline.parquet import dataframe_to_parquet_bytes
from pipeline.paths import DATA_DIR
from pipeline.silver.mapping import apply_mapping, map_columns, load_schema
from pipeline.silver.quality import quality_report
from pipeline.bronze.sources import Source
from pipeline.silver.parsing import apply_types

SILVER_DIR = DATA_DIR / "silver"


def to_silver(df, source_name, source_sha256, approvals=None, schema=None):
    """
    Ren kärna utan diskåtkomst: Bronze-tabell in, Silver-tabell och rapport ut.
    Exakta träffar (och tidigare godkända beslut) döps om. Förslag och okända
    kolumner behålls oförändrade. _bronze_row pekar tillbaka på raden i Bronze.
    """
    schema = schema or load_schema()
    result = map_columns(list(df.columns), schema=schema, approvals=approvals)
    renamed, apply_report = apply_mapping(df, result)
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
    source: Source, store: BronzeStore, out_dir: Path = SILVER_DIR, approvals=None, schema=None
) -> dict:
    """Bronze -> Silver för en källa. approvals=None betyder inget minne (anroparen skickar load_approvals())."""
    parquet, bronze_meta = build_bronze(source, store)
    df = pd.read_parquet(io.BytesIO(parquet))
    silver, report = to_silver(df, source.name, bronze_meta["sha256"], approvals=approvals, schema=schema)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{source.name}.parquet").write_bytes(dataframe_to_parquet_bytes(silver))
    (out_dir / f"{source.name}.silver.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return report