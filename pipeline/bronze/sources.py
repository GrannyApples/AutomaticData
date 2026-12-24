import io
import re
from pathlib import Path
import zipfile
from dataclasses import dataclass
from typing import Callable
import hashlib
import requests


def _identity(raw: bytes) -> bytes:
    return raw



@dataclass(frozen=True)
class Source:
    """
    One source, one name, one filename, and two functions.
    (Network, memory and disk)
    New sources sorted and added by sending in other functions,
    without changing anything alreadyexisting
    """

    name: str
    filename: str
    fetch_raw: Callable[[], bytes]
    unpack: Callable[[bytes], bytes] = _identity

    def fetch(self) -> bytes:
        return self.unpack(self.fetch_raw())


def sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def upload_source(filename: str, raw: bytes) -> Source:
    """
    Uploaded file as source. Name includes the file hash: same file gives the same hash,
    changed file becomes a new source and never write ontop of the original file.
    """
    path = Path(filename)
    stem = re.sub(r"[^a-z0-9]+", "_", path.stem.lower()).strip("_") or "upload"
    return Source(f"{stem}_{sha256_hex(raw)[:8]}", f"{stem}{path.suffix.lower()}", lambda: raw)


def download(url: str, timeout: int = 15) -> bytes:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.content


def extract_from_zip(zip_bytes: bytes, inner_filename: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        if inner_filename not in zf.namelist():
            raise ValueError(f"'{inner_filename}' cant find in archive. Contains: {zf.namelist()}")
        return zf.read(inner_filename)


def zip_source(name: str, inner_filename: str, fetch_raw: Callable[[], bytes]) -> Source:
    return Source(name, inner_filename, fetch_raw, unpack=lambda raw: extract_from_zip(raw, inner_filename))


# Test data.
URL_SOURCES = {
    "online_retail_ii": {
        "url": "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip",
        "inner_filename": "online_retail_II.xlsx",
    },
}


def url_zip_source(name: str) -> Source:
    if name not in URL_SOURCES:
        raise ValueError(f"Unkown source: '{name}'. Available: {list(URL_SOURCES)}")
    cfg = URL_SOURCES[name]
    return zip_source(name, cfg["inner_filename"], lambda: download(cfg["url"]))