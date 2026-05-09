from __future__ import annotations

import argparse

from local_rapidocr_api import recognize_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local RapidOCR inference from Python.")
    parser.add_argument("image", help="Path to a local image.")
    args = parser.parse_args()

    result = recognize_file(args.image)
    print(result.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

