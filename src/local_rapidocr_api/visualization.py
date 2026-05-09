from __future__ import annotations

from html import escape
from math import ceil

from local_rapidocr_api.schemas import OCRResponse, OCRVisualization


DEFAULT_WIDTH = 800
DEFAULT_HEIGHT = 200
PADDING = 20


def _format_number(value: float) -> str:
    if value == int(value):
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _line_label(text: str, score: float | None) -> str:
    if score is None:
        return text
    return f"{text} ({score:.2f})"


def _box_bounds(box: list[list[float]]) -> tuple[float, float, float, float]:
    xs = [point[0] for point in box]
    ys = [point[1] for point in box]
    return min(xs), min(ys), max(xs), max(ys)


def create_ocr_visualization(response: OCRResponse) -> OCRVisualization:
    boxed_lines = [line for line in response.lines if line.box]
    if boxed_lines:
        max_x = max(_box_bounds(line.box or [])[2] for line in boxed_lines)
        max_y = max(_box_bounds(line.box or [])[3] for line in boxed_lines)
        width = ceil(max_x) + PADDING
        height = ceil(max_y) + PADDING
    else:
        width = DEFAULT_WIDTH
        height = DEFAULT_HEIGHT

    elements = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]

    for index, line in enumerate(response.lines, start=1):
        if line.box:
            points = " ".join(
                f"{_format_number(point[0])},{_format_number(point[1])}" for point in line.box
            )
            min_x, min_y, _max_x, max_y = _box_bounds(line.box)
            label_y = min_y - 4 if min_y >= 16 else max_y + 16
            elements.append(
                f'<polygon points="{points}" fill="none" stroke="#ff3b30" '
                'stroke-width="3"/>'
            )
            elements.append(
                f'<text x="{_format_number(min_x)}" y="{_format_number(label_y)}" '
                'font-family="Arial, sans-serif" font-size="16" fill="#111827">'
                f'{index}. {escape(_line_label(line.text, line.score))}</text>'
            )
        else:
            y = PADDING + index * 22
            elements.append(
                f'<text x="{PADDING}" y="{y}" font-family="Arial, sans-serif" '
                f'font-size="16" fill="#111827">{index}. {escape(line.text)}</text>'
            )

    elements.append("</svg>")
    return OCRVisualization(data="\n".join(elements), width=width, height=height)
