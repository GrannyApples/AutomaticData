import time
from pathlib import Path

import pandas as pd

from pipeline.bronze.build import build_bronze
from pipeline.bronze.sources import Source
from pipeline.bronze.store import BronzeStore
from pipeline.silver.approvals import approve, load_approvals
from pipeline.silver.build import build_silver
from pipeline.silver.mapping import map_columns


def score_mapping(columns: list[str], truth: dict, approvals=None) -> dict:
    """
    Kör matcharen på en källas kolumner och jämför med facit ({kolumn: fält eller None}).
    precision: av det matcharen mappade eller föreslog, hur mycket var rätt.
    recall: av standardfälten som finns i källan, hur många hittades.
    """
    if set(columns) != set(truth):
        raise ValueError(f"Facit och kolumner stämmer inte: saknas i facit {sorted(set(columns) - set(truth))}, "
                         f"saknas i källan {sorted(set(truth) - set(columns))}")
    result = map_columns(columns, approvals=approvals)
    exact = dict(result["mapped"])
    suggested = {c: s["target"] for c, s in result["suggested"].items()}
    applied = {**exact, **suggested}
    right = {c: t for c, t in applied.items() if truth[c] == t}
    wrong = {c: {"fick": t, "facit": truth[c]} for c, t in applied.items() if truth[c] != t}
    true_fields = {f for f in truth.values() if f}
    found = set(right.values())
    extras = [c for c, f in truth.items() if f is None]
    return {
        "kolumner": len(columns),
        "standardfält_i_källan": len(true_fields),
        "exakta": len(exact),
        "förslag": len(suggested),
        "precision": round(len(right) / len(applied), 3) if applied else None,
        "recall": round(len(found) / len(true_fields), 3),
        "extra_flaggade": f"{sum(c in result['flagged'] for c in extras)}/{len(extras)}",
        "fel": wrong,
        "missade_fält": sorted(true_fields - found),
        "ambiguous": result["ambiguous"],
    }


def run_chain(source: Source, truth: dict, work_dir: Path) -> dict:
    """
    Kör en källa genom Bronze och Silver med alla rätta godkännanden (en perfekt granskare).
    Mäter datatapp, filstorlekar och tid.
    """
    store = BronzeStore(work_dir / "bronze")
    t0 = time.perf_counter()
    parquet, _ = build_bronze(source, store)
    t_bronze = time.perf_counter() - t0
    raw = store.load(source.name)
    info = store.convert_info(source.name)

    approvals_path = work_dir / "approvals.json"
    for column, field in truth.items():
        if field:
            approve(column, field, source=source.name, path=approvals_path)

    t0 = time.perf_counter()
    report = build_silver(source, store, out_dir=work_dir / "silver", approvals=load_approvals(approvals_path))
    t_silver = time.perf_counter() - t0
    silver = pd.read_parquet(work_dir / "silver" / f"{source.name}.parquet")

    return {
        "rader_in": info["rows_in"],
        "rader_ut_silver": len(silver),
        "kolumner_in": len(info["columns"]),
        "kolumner_ut_silver": silver.shape[1] - 1,                  # minus _bronze_row
        "parse_failures": sum(t["parse_failures"] for t in report["types"].values()),
        "original_bytes": len(raw),
        "parquet_bytes": len(parquet),
        "sek_bronze": round(t_bronze, 2),
        "sek_silver": round(t_silver, 2),
    }