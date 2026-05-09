from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class OCRLine(BaseModel):
    text: str
    score: float | None = None
    box: list[list[float]] | None = None
    words: list[Any] | None = None


class OCRVisualization(BaseModel):
    mime_type: str = "image/svg+xml"
    data: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class OCRResponse(BaseModel):
    text: str
    lines: list[OCRLine]
    elapse: float | None = None
    elapse_list: list[float] | None = None
    line_count: int = Field(ge=0)
    visualization: OCRVisualization | None = None


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
