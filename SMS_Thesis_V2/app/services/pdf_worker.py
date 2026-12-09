"""Standalone, credential-free bounded renderer. Invoked with Python -I."""

import hashlib
import logging
import resource
import sys
from pathlib import Path

MAX_HTML = 262144
MAX_PDF = 8 * 1024 * 1024
FONT_ROOT = Path(__file__).resolve().parents[1] / "static" / "fonts"
FONT_HASHES = {
    "NotoSansKhmer-Regular.ttf": "762ad6882593ed369f47b38c28f7d8be9e13b667ebd47e9ed650c76a26432c49",
    "NotoSansKhmer-Bold.ttf": "329f1c75ca9fc7189fc42d6914b999fac9e37afe4506dd3689343e1d04d4abc3",
}


def render(html):
    from weasyprint import HTML
    from weasyprint.text.fonts import FontConfiguration

    denied = []
    loaded = set()

    from weasyprint.urls import FatalURLFetchingError, URLFetcher, URLFetcherResponse

    class LocalFonts(URLFetcher):
        def fetch(self, url, headers=None):
            name = url.removeprefix("sms-font:///")
            if url != "sms-font:///" + name or name not in FONT_HASHES:
                denied.append(True)
                raise ValueError("Unapproved PDF resource")
            path = FONT_ROOT / name
            if path.is_symlink():
                raise ValueError("Font symlinks are not allowed")
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != FONT_HASHES[name]:
                raise ValueError("Font integrity check failed")
            loaded.add(name)
            return URLFetcherResponse(url, data, {"Content-Type": "font/ttf"})

    try:
        document = HTML(
            string=html,
            url_fetcher=LocalFonts(
                allowed_protocols=(), allow_redirects=False, fail_on_errors=True
            ),
        ).render(font_config=FontConfiguration())
    except FatalURLFetchingError:
        raise ValueError("PDF resource rejected") from None
    if denied or loaded != set(FONT_HASHES) or not 1 <= len(document.pages) <= 8:
        raise ValueError("PDF resource, font or page limit")
    result = document.write_pdf()
    if len(result) > MAX_PDF:
        raise ValueError("PDF output limit")
    return result


def main():
    # Linux enforces address space here. The parent monitors RSS on macOS.
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_PDF,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    logging.disable(logging.CRITICAL)
    raw = sys.stdin.buffer.read(MAX_HTML + 1)
    if not raw or len(raw) > MAX_HTML:
        raise ValueError("HTML input limit")
    sys.stdout.buffer.write(render(raw.decode("utf-8")))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 — worker must never emit document data in a traceback
        # No HTML, names, paths or library exception text leaves this worker.
        sys.stderr.write("PDF rendering failed\n")
        sys.exit(1)
