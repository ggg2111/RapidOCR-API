from __future__ import annotations

import uvicorn

from local_rapidocr_api.config import get_settings


def main() -> None:
    settings = get_settings()
    uvicorn.run(
        "local_rapidocr_api.api:app",
        host=settings.host,
        port=settings.port,
        workers=settings.workers,
    )


if __name__ == "__main__":
    main()

