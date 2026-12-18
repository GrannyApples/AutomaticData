from dataclasses import replace

import pytest

from pipeline.bronze.build import BronzeStore, build_bronze, ingest
from pipeline.bronze.convert import convert_to_parquet
from pipeline.bronze.store import sha256_hex
from testdata.generate import generated_source


class Counter:
    """Räknar hur många gånger en funktion anropas."""

    def __init__(self, fn):
        self.fn, self.calls = fn, 0

    def __call__(self, *args, **kwargs):
        self.calls += 1
        return self.fn(*args, **kwargs)


@pytest.fixture
def store(tmp_path):
    return BronzeStore(tmp_path / "bronze")


@pytest.fixture
def counted(make_webshop):
    rows, _ = make_webshop(n_orders=100)
    source = generated_source("webshop", rows)
    fetches = Counter(source.fetch_raw)
    return replace(source, fetch_raw=fetches), fetches


def test_original_is_stored_untouched_and_reused_without_refetching(store, counted):
    source, fetches = counted

    meta = ingest(source, store)
    raw = store.load("webshop")
    assert meta["sha256"] == sha256_hex(raw) and meta["size_bytes"] == len(raw)
    assert raw[:4] == b"PK\x03\x04"                       # en riktig xlsx, inte en felsida

    ingest(source, store)
    assert fetches.calls == 1                              # andra gången hämtas inget

    ingest(source, store, refresh=True)
    assert fetches.calls == 2


def test_tampered_original_is_detected(store, counted):
    source, _ = counted
    meta = ingest(source, store)
    (store.root / meta["filename"]).write_bytes(b"corrupt")

    with pytest.raises(ValueError, match="Hash"):
        ingest(source, store)


def test_parquet_is_converted_once_and_rebuilt_when_the_original_changes(store, make_webshop):
    convert = Counter(convert_to_parquet)
    first_rows, _ = make_webshop(n_orders=100, seed=1)
    second_rows, _ = make_webshop(n_orders=100, seed=2)

    source_a = generated_source("webshop", first_rows)
    parquet_a, _ = build_bronze(source_a, store, convert)
    build_bronze(source_a, store, convert)
    assert convert.calls == 1                              # cache-träff

    source_b = generated_source("webshop", second_rows)    # samma namn, nytt innehåll
    ingest(source_b, store, refresh=True)
    parquet_b = store.parquet(source_b, convert)

    assert convert.calls == 2                              # hashen ändrades, cachen byggdes om
    assert parquet_b != parquet_a


def test_two_sources_with_the_same_filename_do_not_collide(store, make_webshop):
    rows_a, _ = make_webshop(n_orders=50, seed=1)
    rows_b, _ = make_webshop(n_orders=50, seed=2)
    a = generated_source("shop_a", rows_a, inner_filename="export.xlsx")
    b = generated_source("shop_b", rows_b, inner_filename="export.xlsx")

    ingest(a, store)
    ingest(b, store)

    assert store.load("shop_a") != store.load("shop_b")