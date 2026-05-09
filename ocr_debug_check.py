from __future__ import annotations

import argparse
import json
import mimetypes
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parent
SRC_ROOT = PROJECT_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from local_rapidocr_api.image_source import fetch_remote_image  # noqa: E402
from local_rapidocr_api.schemas import OCRResponse  # noqa: E402
from local_rapidocr_api.service import get_ocr_service  # noqa: E402
from local_rapidocr_api.visualization import create_ocr_visualization  # noqa: E402


DEFAULT_API_URL = "http://localhost:9005/ocr"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "ocr_debug_outputs"

# Quick test config: edit these values, then run `python .\ocr_debug_check.py`.
HARDCODED_SOURCE = "https://bpic.588ku.com/templet_list_pic/24/06/07/7813eff3da1e27fee90b976eac067a9b.jpg"
HARDCODED_MODE = "local"
HARDCODED_API_URL = DEFAULT_API_URL
HARDCODED_OUTPUT_DIR = DEFAULT_OUTPUT_DIR
HARDCODED_PREFIX = "ocr"
HARDCODED_TIMEOUT_SECONDS = 60.0
HARDCODED_RETURN_VISUALIZATION = True


def is_http_source(source: str) -> bool:
    parsed = urlparse(source.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def safe_source_stem(source: str) -> str:
    if is_http_source(source):
        parsed = urlparse(source.strip())
        stem = Path(parsed.path).stem or parsed.netloc
    else:
        stem = Path(source).stem

    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", stem).strip("._-")
    return safe or "image"


def build_output_paths(
    source: str,
    output_dir: Path,
    *,
    prefix: str = "ocr",
    timestamp: str | None = None,
) -> tuple[Path, Path]:
    current_timestamp = timestamp or datetime.now().strftime("%Y%m%d_%H%M%S")
    base_name = f"{prefix}_{current_timestamp}_{safe_source_stem(source)}"
    return output_dir / f"{base_name}.json", output_dir / f"{base_name}.svg"


def save_response_artifacts(
    response: OCRResponse,
    source: str,
    output_dir: Path,
    *,
    prefix: str = "ocr",
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path, svg_path = build_output_paths(source, output_dir, prefix=prefix)

    json_path.write_text(
        json.dumps(response.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    saved_paths = [json_path]
    if response.visualization is not None:
        svg_path.write_text(response.visualization.data, encoding="utf-8")
        saved_paths.append(svg_path)

    return saved_paths


def encode_multipart_form(
    fields: dict[str, str],
    file_field: str,
    file_path: Path,
) -> tuple[bytes, str]:
    boundary = f"----local-rapidocr-{uuid.uuid4().hex}"
    chunks: list[bytes] = []

    for name, value in fields.items():
        chunks.extend(
            [
                f"--{boundary}".encode(),
                f'Content-Disposition: form-data; name="{name}"'.encode(),
                b"",
                value.encode("utf-8"),
            ]
        )

    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.extend(
        [
            f"--{boundary}".encode(),
            (
                f'Content-Disposition: form-data; name="{file_field}"; '
                f'filename="{file_path.name}"'
            ).encode(),
            f"Content-Type: {content_type}".encode(),
            b"",
            file_path.read_bytes(),
            f"--{boundary}--".encode(),
            b"",
        ]
    )

    return b"\r\n".join(chunks), f"multipart/form-data; boundary={boundary}"


def call_api(
    source: str,
    *,
    api_url: str,
    return_visualization: bool,
    timeout_seconds: float,
) -> OCRResponse:
    fields = {"return_visualization": str(return_visualization).lower()}

    if is_http_source(source):
        fields["image_url"] = source
        body = urlencode(fields).encode("utf-8")
        content_type = "application/x-www-form-urlencoded"
    else:
        image_path = Path(source).expanduser().resolve()
        if not image_path.is_file():
            raise FileNotFoundError(f"Image file not found: {image_path}")
        body, content_type = encode_multipart_form(fields, "image_file", image_path)

    request = Request(api_url, data=body, headers={"Content-Type": content_type})
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"OCR API request failed with HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise RuntimeError(f"OCR API request failed: {exc}") from exc

    return OCRResponse.model_validate(payload)


def call_local(source: str, *, return_visualization: bool) -> OCRResponse:
    service = get_ocr_service()

    if is_http_source(source):
        settings = service.settings
        content = fetch_remote_image(
            source,
            max_bytes=settings.max_upload_bytes,
            timeout_seconds=settings.remote_image_timeout_seconds,
        )
        response = service.recognize(content)
    else:
        response = service.recognize_file(source)

    if return_visualization:
        response = response.model_copy(update={"visualization": create_ocr_visualization(response)})
    return response


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run OCR once and save JSON/SVG debug artifacts with a timestamp."
    )
    parser.add_argument(
        "source",
        nargs="?",
        default=HARDCODED_SOURCE,
        help="Image file path or http(s) image URL. Defaults to HARDCODED_SOURCE.",
    )
    parser.add_argument("--mode", choices=["api", "local"], default=HARDCODED_MODE)
    parser.add_argument("--api-url", default=HARDCODED_API_URL)
    parser.add_argument("--output-dir", type=Path, default=HARDCODED_OUTPUT_DIR)
    parser.add_argument("--prefix", default=HARDCODED_PREFIX)
    parser.add_argument("--timeout-seconds", type=float, default=HARDCODED_TIMEOUT_SECONDS)
    parser.add_argument(
        "--no-visualization",
        action="store_false",
        dest="return_visualization",
        default=HARDCODED_RETURN_VISUALIZATION,
        help="Do not request or generate the SVG visualization.",
    )
    args = parser.parse_args()
    if not args.source:
        parser.error("source is required. Pass it on the command line or set HARDCODED_SOURCE.")
    return args


def main() -> None:
    args = parse_args()

    if args.mode == "api":
        response = call_api(
            args.source,
            api_url=args.api_url,
            return_visualization=args.return_visualization,
            timeout_seconds=args.timeout_seconds,
        )
    else:
        response = call_local(args.source, return_visualization=args.return_visualization)

    saved_paths = save_response_artifacts(
        response,
        args.source,
        args.output_dir,
        prefix=args.prefix,
    )

    print(f"OCR line count: {response.line_count}")
    for path in saved_paths:
        print(f"Saved: {path}")


if __name__ == "__main__":
    main()
