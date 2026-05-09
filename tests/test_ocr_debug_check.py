from __future__ import annotations

import importlib.util
from pathlib import Path
from unittest.mock import patch

from local_rapidocr_api.schemas import OCRLine, OCRResponse
from local_rapidocr_api.visualization import create_ocr_visualization


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = PROJECT_ROOT / "ocr_debug_check.py"


def load_debug_script():
    spec = importlib.util.spec_from_file_location("ocr_debug_check", SCRIPT_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_build_output_paths_uses_timestamp_and_safe_source_name(tmp_path: Path) -> None:
    script = load_debug_script()

    json_path, svg_path = script.build_output_paths(
        "https://example.com/images/resume demo.png",
        tmp_path,
        prefix="debug",
        timestamp="20260509_120001",
    )

    assert json_path.name == "debug_20260509_120001_resume_demo.json"
    assert svg_path.name == "debug_20260509_120001_resume_demo.svg"


def test_save_response_artifacts_writes_json_and_svg(tmp_path: Path) -> None:
    script = load_debug_script()
    response = OCRResponse(
        text="name",
        lines=[
            OCRLine(
                text="name",
                score=0.98,
                box=[[10, 20], [110, 20], [110, 50], [10, 50]],
            )
        ],
        line_count=1,
    )
    response = response.model_copy(update={"visualization": create_ocr_visualization(response)})

    saved_paths = script.save_response_artifacts(response, "resume.png", tmp_path)

    assert len(saved_paths) == 2
    assert saved_paths[0].suffix == ".json"
    assert saved_paths[1].suffix == ".svg"
    assert '"text": "name"' in saved_paths[0].read_text(encoding="utf-8")
    assert "<polygon" in saved_paths[1].read_text(encoding="utf-8")


def test_parse_args_uses_hardcoded_defaults_when_source_is_omitted() -> None:
    script = load_debug_script()
    script.HARDCODED_SOURCE = "https://example.com/resume.png"
    script.HARDCODED_MODE = "local"

    with patch("sys.argv", ["ocr_debug_check.py"]):
        args = script.parse_args()

    assert args.source == "https://example.com/resume.png"
    assert args.mode == "local"


def test_parse_args_rejects_missing_source_when_hardcoded_source_is_empty() -> None:
    script = load_debug_script()
    script.HARDCODED_SOURCE = ""

    with patch("sys.argv", ["ocr_debug_check.py"]):
        try:
            script.parse_args()
        except SystemExit as exc:
            assert exc.code == 2
        else:
            raise AssertionError("parse_args should exit when no source is configured")
