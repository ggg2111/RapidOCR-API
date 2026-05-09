"""Local RapidOCR API package."""

from local_rapidocr_api.config import Settings
from local_rapidocr_api.service import OCRService, get_ocr_service, recognize_file

__all__ = ["OCRService", "Settings", "get_ocr_service", "recognize_file"]

