from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile, status

from local_rapidocr_api.config import Settings, get_settings
from local_rapidocr_api.image_source import RemoteImageError, fetch_remote_image
from local_rapidocr_api.schemas import HealthResponse, OCRResponse
from local_rapidocr_api.service import OCRService, get_ocr_service
from local_rapidocr_api.visualization import create_ocr_visualization


@asynccontextmanager
async def lifespan(app: FastAPI):
    service = get_ocr_service()
    service.load()
    yield


app = FastAPI(
    title="Local RapidOCR API",
    version="0.1.0",
    description="HTTP API for local RapidOCR inference.",
    lifespan=lifespan,
)


def get_service() -> OCRService:
    return get_ocr_service()


async def read_image_input(
    image_file: UploadFile | str | None,
    image_url: str | None,
    settings: Settings,
) -> bytes:
    if isinstance(image_file, str):
        if image_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Provide either image_file or image_url, not both.",
            )
        image_url = image_file
        image_file = None

    if image_file is not None:
        content = await image_file.read()
        if not content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty image file.")
        if len(content) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Image exceeds {settings.max_upload_mb} MB limit.",
            )
        return content

    if image_url:
        try:
            return await asyncio.to_thread(
                fetch_remote_image,
                image_url,
                max_bytes=settings.max_upload_bytes,
                timeout_seconds=settings.remote_image_timeout_seconds,
            )
        except RemoteImageError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Provide an uploaded image_file or an image_url.",
    )


@app.get("/health", response_model=HealthResponse)
def health(service: Annotated[OCRService, Depends(get_service)]) -> HealthResponse:
    return HealthResponse(status="ok", model_loaded=service.is_loaded)


@app.post("/ocr", response_model=OCRResponse)
async def ocr_upload(
    image_file: Annotated[
        UploadFile | str | None,
        File(description="Image file upload or absolute http(s) image URL."),
    ] = None,
    image_url: Annotated[str | None, Form(description="Absolute http(s) image URL.")] = None,
    use_det: Annotated[bool | None, Form()] = None,
    use_cls: Annotated[bool | None, Form()] = None,
    use_rec: Annotated[bool | None, Form()] = None,
    return_word_box: Annotated[bool, Form()] = False,
    return_visualization: Annotated[bool, Form()] = False,
    settings: Settings = Depends(get_settings),
    service: OCRService = Depends(get_service),
) -> OCRResponse:
    content = await read_image_input(image_file, image_url, settings)

    try:
        result = service.recognize(
            content,
            use_det=use_det,
            use_cls=use_cls,
            use_rec=use_rec,
            return_word_box=return_word_box,
        )
        if return_visualization:
            return result.model_copy(
                update={"visualization": create_ocr_visualization(result)}
            )
        return result
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
