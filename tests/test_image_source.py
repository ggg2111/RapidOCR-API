from __future__ import annotations

from types import SimpleNamespace
from urllib.error import URLError

import pytest

from local_rapidocr_api import image_source
from local_rapidocr_api.image_source import RemoteImageError, fetch_remote_image, is_http_url


class FakeResponse:
    def __init__(self, content: bytes, content_length: str | None = None) -> None:
        self._content = content
        self.headers = {}
        if content_length is not None:
            self.headers["Content-Length"] = content_length

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self, size: int) -> bytes:
        return self._content[:size]


def test_is_http_url_accepts_only_absolute_http_urls() -> None:
    assert is_http_url("https://example.com/a.jpg")
    assert is_http_url("http://example.com/a.jpg")
    assert not is_http_url("file:///etc/passwd")
    assert not is_http_url("example.com/a.jpg")


def test_fetch_remote_image_returns_downloaded_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: object, timeout: float) -> FakeResponse:
        assert request.full_url == "https://example.com/a.jpg"
        assert timeout == 3
        return FakeResponse(b"image-bytes", content_length="11")

    monkeypatch.setattr(image_source, "urlopen", fake_urlopen)

    content = fetch_remote_image("https://example.com/a.jpg", max_bytes=20, timeout_seconds=3)

    assert content == b"image-bytes"


def test_fetch_remote_image_rejects_non_http_url() -> None:
    with pytest.raises(RemoteImageError) as exc_info:
        fetch_remote_image("file:///tmp/a.jpg", max_bytes=20, timeout_seconds=3)

    assert exc_info.value.status_code == 400
    assert "http(s)" in exc_info.value.detail


def test_fetch_remote_image_rejects_large_content_length(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: object, timeout: float) -> FakeResponse:
        return FakeResponse(b"", content_length="21")

    monkeypatch.setattr(image_source, "urlopen", fake_urlopen)

    with pytest.raises(RemoteImageError) as exc_info:
        fetch_remote_image("https://example.com/a.jpg", max_bytes=20, timeout_seconds=3)

    assert exc_info.value.status_code == 413


def test_fetch_remote_image_rejects_oversized_body(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: object, timeout: float) -> FakeResponse:
        return FakeResponse(b"123456")

    monkeypatch.setattr(image_source, "urlopen", fake_urlopen)

    with pytest.raises(RemoteImageError) as exc_info:
        fetch_remote_image("https://example.com/a.jpg", max_bytes=5, timeout_seconds=3)

    assert exc_info.value.status_code == 413


def test_fetch_remote_image_reports_download_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_urlopen(request: object, timeout: float) -> SimpleNamespace:
        raise URLError("offline")

    monkeypatch.setattr(image_source, "urlopen", fake_urlopen)

    with pytest.raises(RemoteImageError) as exc_info:
        fetch_remote_image("https://example.com/a.jpg", max_bytes=20, timeout_seconds=3)

    assert exc_info.value.status_code == 400
    assert "Failed to download" in exc_info.value.detail
