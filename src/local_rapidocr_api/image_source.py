from __future__ import annotations

from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


class RemoteImageError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def is_http_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def fetch_remote_image(url: str, *, max_bytes: int, timeout_seconds: float) -> bytes:
    cleaned_url = url.strip()
    if not is_http_url(cleaned_url):
        raise RemoteImageError(400, "Image URL must be an absolute http(s) URL.")

    request = Request(cleaned_url, headers={"User-Agent": "local-rapidocr-api/0.1"})
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    if int(content_length) > max_bytes:
                        raise RemoteImageError(413, "Remote image exceeds upload size limit.")
                except ValueError:
                    pass

            content = response.read(max_bytes + 1)
    except HTTPError as exc:
        raise RemoteImageError(400, f"Failed to download image URL: HTTP {exc.code}.") from exc
    except (TimeoutError, URLError) as exc:
        raise RemoteImageError(400, f"Failed to download image URL: {exc}.") from exc

    if not content:
        raise RemoteImageError(400, "Remote image is empty.")
    if len(content) > max_bytes:
        raise RemoteImageError(413, "Remote image exceeds upload size limit.")

    return content
