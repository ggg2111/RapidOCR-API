from __future__ import annotations

from local_rapidocr_api.schemas import OCRLine, OCRResponse
from local_rapidocr_api.visualization import create_ocr_visualization


def test_create_ocr_visualization_draws_white_background_boxes_and_text() -> None:
    response = OCRResponse(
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

    visualization = create_ocr_visualization(response)

    assert visualization.mime_type == "image/svg+xml"
    assert visualization.width == 130
    assert visualization.height == 70
    assert '<rect width="100%" height="100%" fill="#ffffff"' in visualization.data
    assert '<polygon points="10,20 110,20 110,50 10,50"' in visualization.data
    assert "姓名" in visualization.data
    assert "0.98" in visualization.data


def test_create_ocr_visualization_escapes_text() -> None:
    response = OCRResponse(
        text="<name>",
        lines=[
            OCRLine(
                text="<name>",
                box=[[0, 0], [40, 0], [40, 20], [0, 20]],
            )
        ],
        line_count=1,
    )

    visualization = create_ocr_visualization(response)

    assert "&lt;name&gt;" in visualization.data
    assert "<name>" not in visualization.data


def test_create_ocr_visualization_handles_missing_boxes() -> None:
    response = OCRResponse(text="no box", lines=[OCRLine(text="no box")], line_count=1)

    visualization = create_ocr_visualization(response)

    assert visualization.width == 800
    assert visualization.height == 200
    assert "no box" in visualization.data
