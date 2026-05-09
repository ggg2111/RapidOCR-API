from __future__ import annotations

import asyncio
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException, UploadFile

pytest.importorskip("multipart")

from local_rapidocr_api import api
from local_rapidocr_api.api import app, get_service, read_image_input
from local_rapidocr_api.config import Settings
from local_rapidocr_api.schemas import OCRLine, OCRResponse


def test_read_image_input_accepts_url_in_image_file_field(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_fetch_remote_image(url: str, *, max_bytes: int, timeout_seconds: float) -> bytes:
        assert url == "https://example.com/a.jpg"
        assert max_bytes == 1024 * 1024
        assert timeout_seconds == 2
        return b"remote-image"

    monkeypatch.setattr(api, "fetch_remote_image", fake_fetch_remote_image)
    settings = Settings(max_upload_mb=1, remote_image_timeout_seconds=2)

    content = asyncio.run(read_image_input("https://example.com/a.jpg", None, settings))

    assert content == b"remote-image"


def test_read_image_input_rejects_ambiguous_url_fields() -> None:
    settings = Settings()

    with pytest.raises(HTTPException) as exc_info:
        asyncio.run(read_image_input("https://example.com/a.jpg", "https://example.com/b.jpg", settings))

    assert exc_info.value.status_code == 400


def test_read_image_input_reads_uploaded_file() -> None:
    settings = Settings(max_upload_mb=1)
    upload = UploadFile(file=BytesIO(b"local-image"), filename="a.jpg")

    content = asyncio.run(read_image_input(upload, None, settings))

    assert content == b"local-image"


def test_ocr_can_return_visualization() -> None:
    class FakeService:
        def recognize(self, image: bytes, **kwargs: object) -> OCRResponse:
            assert image == b"image"
            return OCRResponse(
                text="姓名",
                lines=[
                    OCRLine(
                        text="姓名",
                        score=0.98,
                        box=[[10, 20], [110, 20], [110, 50], [10, 50]],
                    )
                ],
                line_count=1,
            )

    app.dependency_overrides[get_service] = lambda: FakeService()
    client = TestClient(app)

    response = client.post(
        "/ocr",
        data={"return_visualization": "true"},
        files={"image_file": ("resume.png", b"image", "image/png")},
    )

    app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["visualization"]["mime_type"] == "image/svg+xml"
    assert "<polygon" in body["visualization"]["data"]
    assert "姓名" in body["visualization"]["data"]
