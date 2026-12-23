import pandas as pd


def parse_text(s: pd.Series) -> pd.Series:
    return s.astype("string")


def parse_id(s: pd.Series) -> pd.Series:
    """Identifier is text(str). Values(ints) that have been stored as floats. (13085.0) becomes '13085'."""
    out = s.astype("string").str.strip()
    if pd.api.types.is_float_dtype(s):
        whole = s.notna() & (s % 1 == 0)
        out = out.mask(whole, s[whole].astype("int64").astype("string"))
    return out


def parse_int(s: pd.Series) -> pd.Series:
    num = pd.to_numeric(s, errors="coerce")
    return num.where(num % 1 == 0).astype("Int64")          # 2.5 är inget heltal


def parse_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").astype("Float64")


def parse_timestamp(s: pd.Series) -> pd.Series:
    """ All sources get saved as a standardized UTC timestamp for streamlined timezone"""
    return pd.to_datetime(s, errors="coerce", format="mixed", utc=True).dt.tz_localize(None)


# Registret mappar typnamn i registry.yaml till parsers. Nya typer läggs till här.
PARSERS = {
    "text": parse_text,
    "id": parse_id,
    "int": parse_int,
    "float": parse_float,
    "timestamp": parse_timestamp,
}


def apply_types(df: pd.DataFrame, schema: dict, max_examples: int = 20):
    """
    Applies Types to columns that have a standardizedfield with set type.
    Values that can not be translated in Typed colum becomes null in the typed colum but row still exists,
    incorrect values are counted and listed. Originalvalue stays in bronze, same rownr as bronze_row.
    """
    out = df.copy()
    report = {}
    for field, spec in schema.items():
        type_name = spec.get("type")
        if type_name is None:
            continue
        if type_name not in PARSERS:
            raise ValueError(f"Okänd typ '{type_name}' för fältet '{field}'. Stöd: {sorted(PARSERS)}")
        if field not in out.columns:
            continue

        before = out[field]
        parsed = PARSERS[type_name](before)
        failed = before.notna() & parsed.isna()
        out[field] = parsed
        report[field] = {
            "type": type_name,
            "parse_failures": int(failed.sum()),
            "failed_rows": failed.to_numpy().nonzero()[0][:max_examples].tolist(),
        }

    assert len(out) == len(df), "Rader försvann vid typning"
    return out, report