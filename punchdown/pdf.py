"""PDFs made on the server from one of the app's own pages, by WeasyPrint.

WeasyPrint asks for every file the page names. It is given the app's static
files and the ones the caller passes, and nothing else, so nothing in a page
can make the server fetch an address on its network.
"""

import logging
import mimetypes
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from flask import current_app, request
from weasyprint import HTML
from weasyprint.urls import URLFetcher, URLFetcherResponse
from werkzeug.security import safe_join

# It reports each CSS property it doesn't know on every PDF.
logging.getLogger("weasyprint").setLevel(logging.ERROR)
logging.getLogger("fontTools").setLevel(logging.ERROR)


def _local(url: str, files: dict) -> tuple[bytes, str]:
    """A file and its type, or ValueError, which leaves it out of the PDF."""
    parts = urlsplit(url)
    path = unquote(parts.path)
    if parts.scheme not in ("http", "https") or parts.netloc != request.host:
        raise ValueError(f"not this app's: {url}")
    if path in files:
        return files[path]
    found = safe_join(current_app.static_folder, path.removeprefix("/static/")) or ""
    if not path.startswith("/static/") or not Path(found).is_file():
        raise ValueError(f"not a file a PDF may use: {url}")
    return Path(found).read_bytes(), mimetypes.guess_type(found)[0] or "application/octet-stream"


def render(html: str, files: dict[str, tuple[bytes, str]]) -> bytes:
    class Fetcher(URLFetcher):
        def fetch(self, url, headers=None):
            body, kind = _local(url, files)
            return URLFetcherResponse(url, body=body, headers={"Content-Type": kind})

    return HTML(string=html, base_url=request.host_url, url_fetcher=Fetcher()).write_pdf()


def file_name(name: str) -> str:
    return (re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", name).strip() or "Download") + ".pdf"
