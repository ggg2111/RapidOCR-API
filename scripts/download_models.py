from __future__ import annotations

import argparse
from pathlib import Path
from urllib.request import urlretrieve


def download(url: str, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url} -> {output}")
    urlretrieve(url, output)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Download OCR model files into the local models directory. "
            "Use URLs from the official RapidOCR model list."
        )
    )
    parser.add_argument("--det-url", help="Detection model URL.")
    parser.add_argument("--cls-url", help="Direction classifier model URL.")
    parser.add_argument("--rec-url", help="Recognition model URL.")
    parser.add_argument("--keys-url", help="Recognition dictionary URL.")
    parser.add_argument("--output-dir", default="models", help="Directory for downloaded files.")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    downloads = {
        "ch_PP-OCRv4_det_infer.onnx": args.det_url,
        "ch_ppocr_mobile_v2.0_cls_infer.onnx": args.cls_url,
        "ch_PP-OCRv4_rec_infer.onnx": args.rec_url,
        "ppocr_keys_v1.txt": args.keys_url,
    }

    for filename, url in downloads.items():
        if url:
            download(url, output_dir / filename)


if __name__ == "__main__":
    main()

