import time
from pathlib import Path

import pandas as pd

from pipeline.bronze.build import build_bronze
from pipeline.bronze.sources import Source
from pipeline.bronze.store import BronzeStore
from pipeline.silver.approvals import approve, load_approvals
from pipeline.silver.build import build_silver
from pipeline.silver.mapping import map_columns


def score_mapping(columns: list[str], truth: dict, schema: dict, approvals=None) -> dict:
    """Runs the matcher on a source's columns and compares the results against the ground truth ({column: field or None}).
    - Precision: Of the columns the matcher mapped or suggested, how many were correct.
    - Recall: Of the standard fields present in the source, how many were identified.

    schema decides which fields the matcher may choose from, so the same truth can be scored
    against different models (or a restricted schema, to reproduce older numbers).
    """
    if set(columns) != set(truth):
        raise ValueError(
            f"Ground truth and columns do not match: "
            f"missing from ground truth {sorted(set(columns) - set(truth))}, "
            f"missing from source {sorted(set(truth) - set(columns))}"
        )
    result = map_columns(columns, schema, approvals=approvals)
    exact = dict(result["mapped"])
    suggested = {c: s["target"] for c, s in result["suggested"].items()}
    applied = {**exact, **suggested}
    right = {c: t for c, t in applied.items() if truth[c] == t}
    wrong = {c: {"recieved": t, "expected": truth[c]} for c, t in applied.items() if truth[c] != t}
    true_fields = {f for f in truth.values() if f}
    found = set(right.values())
    extras = [c for c, f in truth.items() if f is None]
    return {
        "columns": len(columns),
        "standard_fields_in_source": len(true_fields),
        "exact": len(exact),
        "suggested": len(suggested),
        "precision": round(len(right) / len(applied), 3) if applied else None,
        "recall": round(len(found) / len(true_fields), 3),
        "extras_flagged": f"{sum(c in result['flagged'] for c in extras)}/{len(extras)}",
        "incorrect": wrong,
        "missed_fields": sorted(true_fields - found),
        "ambiguous": result["ambiguous"],
    }


def run_chain(source: Source, truth: dict, work_dir: Path, model: str) -> dict:
    """
    Runs a source through Bronze and Silver with all correct approvals
    (a perfect reviewer).

    Measures data loss, file sizes, and execution time.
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
    report = build_silver(source, store, model=model, out_dir=work_dir / "silver",
                          approvals=load_approvals(approvals_path))
    t_silver = time.perf_counter() - t0
    silver = pd.read_parquet(work_dir / "silver" / f"{source.name}.parquet")

    return {
        "rows_in": info["rows_in"],
        "rows_out_silver": len(silver),
        "columns_in": len(info["columns"]),
        "columns_out_silver": silver.shape[1] - 1,  # Excluding _bronze_row
        "parse_failures": sum(t["parse_failures"] for t in report["types"].values()),
        "original_bytes": len(raw),
        "parquet_bytes": len(parquet),
        "seconds_bronze": round(t_bronze, 2),
        "seconds_silver": round(t_silver, 2),
    }