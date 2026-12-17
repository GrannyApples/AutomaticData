import io
import zipfile
from dataclasses import dataclass
from typing import Callable

import requests


def _identity(raw: bytes) -> bytes:
    return raw


@dataclass(frozen=True)
class Source:
    """
    En källa = ett namn, ett filnamn och två funktioner: hur man hämtar bytes
    (nätverk, minne, disk) och hur de packas upp. Nya sorters källor läggs till
    genom att skicka in andra funktioner, utan att ändra något befintligt.
    """

    name: str
    filename: str
    fetch_raw: Callable[[], bytes]
    unpack: Callable[[bytes], bytes] = _identity

    def fetch(self) -> bytes:
        return self.unpack(self.fetch_raw())


def download(url: str, timeout: int = 15) -> bytes:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.content


def extract_from_zip(zip_bytes: bytes, inner_filename: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        if inner_filename not in zf.namelist():
            raise ValueError(f"'{inner_filename}' finns inte i arkivet. Innehåll: {zf.namelist()}")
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
        raise ValueError(f"Okänd källa: '{name}'. Tillgängliga: {list(URL_SOURCES)}")
    cfg = URL_SOURCES[name]
    return zip_source(name, cfg["inner_filename"], lambda: download(cfg["url"]))