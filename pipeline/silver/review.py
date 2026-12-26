import pandas as pd

from pipeline.silver.approvals import APPROVALS_PATH, reject, approve

LEAVE = "(lämna)"
REJECT = "(avvisa)"
COLUMNS = ["column", "status", "suggestion", "score", "decision"]

def review_table(columns: list[str], result: dict):
    """Splits column for review"""
    exact = pd.DataFrame([{"column": c, "field":f} for c, f in result["mapped"].items()], columns=["column", "field"])
    rows= []
    for col in columns:
        if col in result["mapped"]:
            continue
        if col in result["suggested"]:
            s = result["suggested"][col]
            rows.append([col, "suggested",s["target"], s["score"], LEAVE])
        elif col in result["ambiguous"]:
            rows.append([col, "ambiguous", ", ".join(result["ambiguous"][col]), None, LEAVE])
        else:
            rows.append([col, "unknown", "", None, LEAVE])

    return exact, pd.DataFrame(rows, columns=COLUMNS)

def apply_review(table: pd.DataFrame, source_name: str, path= APPROVALS_PATH):
    """Reviewed items are approved or rejected."""
    approved = rejected = 0
    for row in table.itertuples():
        if row.decision == LEAVE:
            continue
        suggestion = row.suggestion if row.status == "suggested" else None
        if suggestion and row.decision != suggestion:
            reject(row.column, suggestion, source=source_name, path=path)
            rejected += 1
        if row.decision != REJECT:
            approve(row.column, row.decision, source=source_name, path=path)
            approved += 1
    return approved, rejected

