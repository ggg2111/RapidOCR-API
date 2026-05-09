from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="OCR_",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Local RapidOCR API"
    host: str = "0.0.0.0"
    port: int = 9005
    workers: int = 1

    model_root: Path = Path("models")
    det_model_path: Path | None = Path("ch_PP-OCRv4_det_infer.onnx")
    cls_model_path: Path | None = Path("ch_ppocr_mobile_v2.0_cls_infer.onnx")
    rec_model_path: Path | None = Path("ch_PP-OCRv4_rec_infer.onnx")
    rec_keys_path: Path | None = Path("ppocr_keys_v1.txt")
    require_local_models: bool = True

    text_score: float = Field(default=0.5, ge=0, le=1)
    use_det: bool = True
    use_cls: bool = True
    use_rec: bool = True
    max_upload_mb: int = Field(default=20, gt=0)
    remote_image_timeout_seconds: float = Field(default=10, gt=0)
    extra_rapidocr_params: dict[str, Any] = Field(default_factory=dict)

    @field_validator("extra_rapidocr_params", mode="before")
    @classmethod
    def parse_extra_params(cls, value: Any) -> dict[str, Any]:
        if value in (None, ""):
            return {}
        if isinstance(value, dict):
            return value
        if isinstance(value, str):
            parsed = json.loads(value)
            if not isinstance(parsed, dict):
                raise ValueError("extra_rapidocr_params must be a JSON object")
            return parsed
        raise TypeError("extra_rapidocr_params must be a dict or JSON string")

    def resolve_model_path(self, path: Path | None) -> Path | None:
        if path is None:
            return None
        return path if path.is_absolute() else self.model_root / path

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def rapidocr_params(self) -> dict[str, Any]:
        params: dict[str, Any] = {
            "Global.text_score": self.text_score,
            **self.extra_rapidocr_params,
        }

        path_map = {
            "Det.model_path": self.resolve_model_path(self.det_model_path),
            "Cls.model_path": self.resolve_model_path(self.cls_model_path),
            "Rec.model_path": self.resolve_model_path(self.rec_model_path),
            "Rec.rec_keys_path": self.resolve_model_path(self.rec_keys_path),
        }
        for key, value in path_map.items():
            if value is None:
                continue
            if not self.require_local_models and not value.exists():
                continue
            params[key] = str(value)

        return params

    def validate_local_models(self) -> None:
        if not self.require_local_models:
            return

        required: list[tuple[str, Path | None, bool]] = [
            ("det", self.resolve_model_path(self.det_model_path), self.use_det),
            ("cls", self.resolve_model_path(self.cls_model_path), self.use_cls),
            ("rec", self.resolve_model_path(self.rec_model_path), self.use_rec),
        ]
        missing = [f"{name}: {path}" for name, path, enabled in required if enabled and not path]
        missing.extend(
            f"{name}: {path}" for name, path, enabled in required if enabled and path and not path.exists()
        )

        rec_keys = self.resolve_model_path(self.rec_keys_path)
        if self.rec_keys_path is not None and rec_keys and not rec_keys.exists():
            missing.append(f"rec_keys: {rec_keys}")

        if missing:
            joined = "\n".join(f"- {item}" for item in missing)
            raise FileNotFoundError(
                "Local OCR model files are required but were not found:\n"
                f"{joined}\n"
                "Set OCR_*_MODEL_PATH to existing files or set OCR_REQUIRE_LOCAL_MODELS=false "
                "for development only."
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
