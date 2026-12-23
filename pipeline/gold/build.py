import json
from pathlib import Path
import pandas as pd
from pipeline.parquet import dataframe_to_parquet_bytes
from pipeline.paths import DATA_DIR
from pipeline.silver.build import SILVER_DIR
from pipeline.gold.conform import SilverSource
from pipeline.gold.model import build_gold_tables


GOLD_DIR = DATA_DIR / "gold"


def build_gold(source_names: list[str], silver_dir: Path = SILVER_DIR, out_dir: Path = GOLD_DIR, schema=None) -> dict:
    """Silver -> Gold för en uppsättning källor. Hela Gold byggs om varje gång (nycklarna är bara giltiga inom en bygge)."""
    sources = []
    for name in source_names:
        df = pd.read_parquet(silver_dir / f"{name}.parquet")
        report = json.loads((silver_dir / f"{name}.silver.json").read_text(encoding="utf-8"))
        sources.append(SilverSource(name, df, report["source_sha256"]))

    tables, report = build_gold_tables(sources, schema=schema)

    out_dir.mkdir(parents=True, exist_ok=True)
    for table_name, df in tables.items():
        (out_dir / f"{table_name}.parquet").write_bytes(dataframe_to_parquet_bytes(df))
    (out_dir / "gold.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report