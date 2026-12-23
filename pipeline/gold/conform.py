from dataclasses import dataclass
import pandas as pd
from pipeline.silver.parsing import apply_types


@dataclass(frozen=True)
class SilverSource:
    name: str
    df: pd.DataFrame
    sha256: str


def conform_sources(sources: list[SilverSource], schema: dict) -> pd.DataFrame:
    """
    Merges multiple sources into a single dataframe. Missing fields as a source become null.
     Type is the same as silver, so Types are defined in one place.
    """
    frames = []
    for key, src in enumerate(sources, start=1):
        df, _ = apply_types(src.df.reindex(columns=list(schema)), schema)
        df.insert(0, "source_key", key)
        df["source_row"] = src.df["_bronze_row"].to_numpy()
        frames.append(df)
    return pd.concat(frames, ignore_index=True)