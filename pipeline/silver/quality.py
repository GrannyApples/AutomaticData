import pandas as pd


def quality_report(df: pd.DataFrame, schema: dict, ignore=("_bronze_row",)) -> dict:
    """
    Measures without changing: nullvalues, duplicates and rulebreaks per the standardizedfields.
    Rows is never removed here. Wrong assumptions are fixed in the next step, not silver.
    """
    columns = [c for c in df.columns if c not in ignore]
    fields = {}
    for field, spec in schema.items():
        if field not in df.columns:
            continue
        s = df[field]
        entry = {
            "nulls": int(s.isna().sum()),
            "null_rate": round(float(s.isna().mean()), 4) if len(df) else 0.0,
        }
        if spec.get("positive") and pd.api.types.is_numeric_dtype(s):
            entry["non_positive"] = int((s <= 0).sum())
        fields[field] = entry

    return {
        "rows": len(df),
        "duplicate_rows": int(df[columns].duplicated().sum()),
        "fields": fields,
    }