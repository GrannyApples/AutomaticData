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
    Slår ihop alla källor till en tabell med standardfälten i registrets typer. Fält som en källa
    saknar blir null. Typningen är samma som i Silver, så typerna definieras på ett ställe.
    """
    frames = []
    for key, src in enumerate(sources, start=1):
        df, _ = apply_types(src.df.reindex(columns=list(schema)), schema)
        df.insert(0, "source_key", key)
        df["source_row"] = src.df["_bronze_row"].to_numpy()
        frames.append(df)
    return pd.concat(frames, ignore_index=True)