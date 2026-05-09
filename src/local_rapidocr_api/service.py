from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

from local_rapidocr_api.config import Settings, get_settings
from local_rapidocr_api.schemas import OCRLine, OCRResponse


class OCRService:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._engine: Any | None = None
        self._lock = Lock()

    @property
    def is_loaded(self) -> bool:
        return self._engine is not None

    def load(self) -> None:
        with self._lock:
            if self._engine is not None:
                return

            self.settings.validate_local_models()

            try:
                from rapidocr import RapidOCR
            except ImportError as exc:
                raise RuntimeError(
                    "rapidocr is not installed. Run `pip install -e .` or install project dependencies."
                ) from exc

            self._engine = RapidOCR(params=self.settings.rapidocr_params())

    def recognize(
        self,
        image: str | bytes | Path,
        *,
        use_det: bool | None = None,
        use_cls: bool | None = None,
        use_rec: bool | None = None,
        return_word_box: bool = False,
    ) -> OCRResponse:
        self.load()
        assert self._engine is not None

        result = self._engine(
            image,
            use_det=self.settings.use_det if use_det is None else use_det,
            use_cls=self.settings.use_cls if use_cls is None else use_cls,
            use_rec=self.settings.use_rec if use_rec is None else use_rec,
            return_word_box=return_word_box,
        )
        return normalize_result(result)

    def recognize_file(self, image_path: str | Path, **kwargs: Any) -> OCRResponse:
        return self.recognize(Path(image_path), **kwargs)


def _to_python(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, tuple):
        return [_to_python(item) for item in value]
    if isinstance(value, list):
        return [_to_python(item) for item in value]
    if isinstance(value, dict):
        return {key: _to_python(item) for key, item in value.items()}
    return value


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_result(result: Any) -> OCRResponse:
    if hasattr(result, "to_json"):
        raw_lines = result.to_json()
        lines = [
            OCRLine(
                text=str(item.get("txt", "")),
                score=_to_float(item.get("score")),
                box=_to_python(item.get("box")),
                words=_to_python(item.get("words") or item.get("word_results")),
            )
            for item in raw_lines
        ]
    else:
        boxes = _to_python(getattr(result, "boxes", None)) or []
        txts = list(getattr(result, "txts", None) or [])
        scores = list(getattr(result, "scores", None) or [])
        word_results = list(getattr(result, "word_results", None) or [])
        lines = []
        for index, text in enumerate(txts):
            lines.append(
                OCRLine(
                    text=str(text),
                    score=_to_float(scores[index] if index < len(scores) else None),
                    box=boxes[index] if index < len(boxes) else None,
                    words=_to_python(word_results[index] if index < len(word_results) else None),
                )
            )

    text = "\n".join(line.text for line in lines)
    return OCRResponse(
        text=text,
        lines=lines,
        elapse=_to_float(getattr(result, "elapse", None)),
        elapse_list=_to_python(getattr(result, "elapse_list", None)),
        line_count=len(lines),
    )


@lru_cache(maxsize=1)
def get_ocr_service() -> OCRService:
    return OCRService()


def recognize_file(image_path: str | Path, **kwargs: Any) -> OCRResponse:
    return get_ocr_service().recognize_file(image_path, **kwargs)

