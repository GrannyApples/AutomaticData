import pytest

from pipeline.bronze import sources
from pipeline.bronze.sources import download, zip_source
from testdata.generate import pack_zip


class FakeResponse:
    def __init__(self, content=b"", status=200):
        self.content, self.status = content, status

    def raise_for_status(self):
        if self.status >= 400:
            raise RuntimeError(f"HTTP {self.status}")


def test_download_returns_the_response_bytes(monkeypatch):
    monkeypatch.setattr(sources.requests, "get", lambda url, timeout: FakeResponse(b"data"))
    assert download("https://example.test/file") == b"data"


def test_download_fails_loudly_on_http_error(monkeypatch):
    monkeypatch.setattr(sources.requests, "get", lambda url, timeout: FakeResponse(status=404))
    with pytest.raises(RuntimeError):
        download("https://example.test/missing")


def test_zip_source_unpacks_the_named_file():
    source = zip_source("x", "inner.txt", lambda: pack_zip("inner.txt", b"hello"))
    assert source.fetch() == b"hello"


def test_zip_source_names_the_archive_content_when_file_is_missing():
    source = zip_source("x", "wrong.txt", lambda: pack_zip("inner.txt", b"hello"))
    with pytest.raises(ValueError, match="inner.txt"):
        source.fetch()