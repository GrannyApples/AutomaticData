from typing import Callable
from pipeline.bronze.convert import convert_to_parquet
from pipeline.bronze.sources import Source
from pipeline.bronze.store import BronzeStore


def ingest(source: Source, store: BronzeStore, refresh: bool = False) -> dict:
    """Bronze-ingången för alla källor: hämta om originalet saknas, annars återanvänd och verifiera."""
    if refresh or not store.has(source.name):
        return store.save(source, source.fetch())
    store.load(source.name)  # kastar fel om filen har ändrats
    return store.meta(source.name)


def build_bronze(source: Source, store: BronzeStore, convert: Callable = convert_to_parquet):
    """Hela Bronze-steget: skaffa originalet, verifiera, konvertera. Returnerar (parquet-bytes, metadata)."""
    meta = ingest(source, store)
    return store.parquet(source, convert), meta