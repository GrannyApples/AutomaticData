import io
import pandas as pd
from pathlib import Path
from pipeline.parquet import dataframe_to_parquet_bytes
import json
import csv


def xlsx_to_dataframe(xlsx_bytes: bytes) -> dict[str, pd.DataFrame]:
    """Converts an xlsx file to a pandas dataframe"""
    return pd.read_excel(io.BytesIO(xlsx_bytes), sheet_name=None)



def find_mixed_type_columns(df: pd.DataFrame) -> dict[str, dict[str, int]]:
    """Hittar object kolumner som blandar Python-typer,
     tex single letter prefixes or suffixes
    like Invoice is usually just int64, but sometimes
    it has a C prefix(start letter) or A suffix(end letter)

    """
    result = {}
    for col in df.select_dtypes(include=["object", "str"]).columns:
        types = df[col].dropna().map(type).value_counts()

        if len(types) > 1:
            result[col] = {t.__name__: int(n) for t, n in types.items()}
    return result


def stringify_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Castar angivna kolumner till str. håller "nan" som null ."""
    out = df.copy()
    for col in columns:
        out[col] = out[col].where(out[col].isna(), out[col].astype(str))
    return out

##Depricated
def xlsx_bytes_to_parquet_depricated(xlsx_bytes: bytes) -> tuple[bytes, dict]:
    """XLSX to parquet bytes, with metadata"""
    sheets =xlsx_to_dataframe(xlsx_bytes)
    frames = list(sheets.values())

    columns = list(frames[0].columns)
    if any(list(f.columns) != columns for f in frames):
        raise ValueError("different columns cant merge")

    df = pd.concat(frames, ignore_index=True)
    mixed = find_mixed_type_columns(df)
    df = stringify_columns(df, list(mixed))
    parquet = dataframe_to_parquet_bytes(df, compression="gzip")

    metadata = {
        "sheets": list(sheets),
        "rows_in": sum(len(f) for f in frames),
        "rows_out": len(df),
        "columns": columns,
        "cast_to_str": list(mixed),
        "parquet_bytes": len(parquet),
    }
    return parquet, metadata


def _finish(df: pd.DataFrame, rows_in: int, extra: dict):
    """Gemensamt slutsteg för alla format: blandade typer till text, skriv Parquet, samla metadata."""
    mixed = find_mixed_type_columns(df)
    df = stringify_columns(df, list(mixed))
    parquet = dataframe_to_parquet_bytes(df)
    meta = {
        "rows_in": rows_in,
        "rows_out": len(df),
        "columns": list(df.columns),
        "cast_to_str": list(mixed),
        "parquet_bytes": len(parquet),
        **extra,
    }
    return parquet, meta

# ---------- xlsx ----------
def xlsx_bytes_to_parquet(xlsx_bytes: bytes):
    sheets = xlsx_to_dataframe(xlsx_bytes)
    frames = list(sheets.values())
    columns = list(frames[0].columns)
    if any(list(f.columns) != columns for f in frames):
        raise ValueError("Bladen har olika kolumner, kan inte slås ihop")
    df = pd.concat(frames, ignore_index=True)
    return _finish(df, sum(len(f) for f in frames), {"sheets": list(sheets)})

# ---------- csv ----------
def _decode_text(raw: bytes):
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1"), "latin-1"

# ---------- json ----------
def _flatten(obj: dict, prefix: str = "") -> dict:
    out = {}
    for key, value in obj.items():
        if isinstance(value, dict) and value:
            out.update(_flatten(value, f"{prefix}{key}."))
        else:
            out[f"{prefix}{key}"] = None if value == {} else value
    return out

def _detect_delimiter(text: str) -> str:
    """Den avgränsare som ger flest fält på rubrikraden (citattecken respekteras)."""
    header = text.splitlines()[0] if text else ""
    counts = {d: len(next(csv.reader([header], delimiter=d), [])) for d in ",;\t|"}
    best = max(counts, key=counts.get)
    return best if counts[best] > 1 else ","

def csv_bytes_to_parquet(raw: bytes):
    text, encoding = _decode_text(raw)
    delimiter = _detect_delimiter(text)
    # Allt läses som text. Bronze bevarar originalet (inga bortklippta nollor i ID), Silver typar.
    # Bara tomma fält blir null, så t.ex. landskoden 'NA' (Namibia) inte tolkas som saknat värde.
    df = pd.read_csv(io.StringIO(text), sep=delimiter, dtype=str, keep_default_na=False, na_values=[""])
    rows_in = sum(1 for row in csv.reader(io.StringIO(text), delimiter=delimiter) if row) - 1
    if len(df) != rows_in:
        raise ValueError(f"CSV: {rows_in} dataposter i filen men {len(df)} rader lästes in")
    return _finish(df, rows_in, {"encoding": encoding, "delimiter": delimiter})

def _records(data) -> list[dict]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if len(lists) == 1:
            return lists[0]
        if len(data) == 1 and isinstance(next(iter(data.values())), dict):
            return [next(iter(data.values()))]
        return [data]
    raise ValueError("JSON: förväntade en lista med poster eller ett objekt")

def _is_object_list(value) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(v, dict) for v in value)

def _explode(records: list[dict]):
    """En rad per post. Har posterna exakt en lista med objekt (t.ex. orderrader) blir det en rad per objekt."""
    keys = {k for r in records for k, v in r.items() if _is_object_list(v)}
    if len(keys) != 1:
        return [_flatten(r) for r in records], None
    key = next(iter(keys))
    rows = []
    for record in records:
        base = _flatten({k: v for k, v in record.items() if k != key})
        items = record.get(key) or []
        if not items:
            rows.append(base)                      # en post utan rader försvinner inte
        rows.extend({**base, **_flatten({key: item})} for item in items)
    return rows, key

def json_bytes_to_parquet(raw: bytes):
    records = _records(json.loads(raw.decode("utf-8-sig")))
    rows, exploded_on = _explode(records)
    for row in rows:                               # kvarvarande listor och objekt sparas som JSON-text
        for key, value in row.items():
            if isinstance(value, (list, dict)):
                row[key] = json.dumps(value, ensure_ascii=False)
    df = pd.DataFrame(rows)
    return _finish(df, len(rows), {"records_in": len(records), "exploded_on": exploded_on})

CONVERTERS = {".xlsx": xlsx_bytes_to_parquet, ".csv": csv_bytes_to_parquet, ".json": json_bytes_to_parquet}

def convert_to_parquet(filename: str, raw: bytes):
    suffix = Path(filename).suffix.lower()
    if suffix not in CONVERTERS:
        raise ValueError(f"Inget stöd för filformatet '{suffix}'. Stöd: {sorted(CONVERTERS)}")
    return CONVERTERS[suffix](raw)

