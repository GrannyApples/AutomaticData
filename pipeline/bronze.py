import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from pipeline.convert import convert_to_parquet
from pipeline.paths import DATA_DIR
from pipeline.sources import Source

BRONZE_DIR = DATA_DIR / "bronze"


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class BronzeStore:
    """Sparar originalbytes orörda med hash, och härledd Parquet bredvid. Roten injiceras."""

    def __init__(self, root: Path = BRONZE_DIR):
        self.root = root

    def _path(self, name: str, suffix: str) -> Path:
        return self.root / f"{name}{suffix}"

    def has(self, name: str) -> bool:
        return self._path(name, ".meta.json").exists()

    def meta(self, name: str) -> dict:
        return json.loads(self._path(name, ".meta.json").read_text(encoding="utf-8"))

    def save(self, source: Source, raw: bytes) -> dict:
        self.root.mkdir(parents=True, exist_ok=True)
        stored_name = f"{source.name}__{source.filename}"
        (self.root / stored_name).write_bytes(raw)
        meta = {
            "source": source.name,
            "filename": stored_name,
            "original_filename": source.filename,
            "sha256": sha256_hex(raw),
            "size_bytes": len(raw),
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }
        self._path(source.name, ".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return meta

    def load(self, name: str) -> bytes:
        meta = self.meta(name)
        raw = (self.root / meta["filename"]).read_bytes()
        if sha256_hex(raw) != meta["sha256"]:
            raise ValueError(f"Hash stämmer inte för {meta['filename']}, filen har ändrats")
        return raw

    def parquet(self, source: Source, convert: Callable = convert_to_parquet) -> bytes:
        """Parquet-cache kopplad till originalets hash. Konverterar bara om cachen saknas eller är gammal."""
        raw = self.load(source.name)  # hash-verifierad
        sha = self.meta(source.name)["sha256"]
        parquet_path = self._path(source.name, ".parquet")
        info_path = self._path(source.name, ".convert.json")

        if parquet_path.exists() and info_path.exists():
            if json.loads(info_path.read_text(encoding="utf-8")).get("source_sha256") == sha:
                return parquet_path.read_bytes()

        parquet, info = convert(source.filename, raw)
        info["source_sha256"] = sha
        parquet_path.write_bytes(parquet)
        info_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
        return parquet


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