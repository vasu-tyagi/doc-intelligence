"""Complex-PDF extraction route: OpenDataLoader with a PyMuPDF fallback.

This module is ISOLATED and REMOVABLE. OpenDataLoader runs a bundled Java tool;
if its package is missing, Java is absent, or it errors at runtime, the route
falls back to PyMuPDF without affecting the rest of the system. Both paths return
the same `PageText` shape, and `route` records which one actually ran.
"""

import logging
import re
import tempfile
from pathlib import Path

import fitz  # PyMuPDF, the fallback extractor

from app.extraction.base import Extractor, ExtractionError, PageText

logger = logging.getLogger(__name__)

# Page separator handed to OpenDataLoader; %page-number% is substituted by the
# tool. We parse it back out to recover per-page text and page numbers.
_PAGE_SEPARATOR = "\n<<<ODL-PAGE %page-number%>>>\n"
_PAGE_MARKER = re.compile(r"<<<ODL-PAGE (\d+)>>>")


class OpenDataLoaderExtractor(Extractor):
    route = "opendataloader"

    def extract(self, file_path: str) -> list[PageText]:
        try:
            return _extract_with_opendataloader(file_path)
        except Exception as exc:  # noqa: BLE001 - isolation boundary by design
            logger.warning(
                "OpenDataLoader route failed (%s: %s); falling back to PyMuPDF.",
                type(exc).__name__,
                exc,
            )
            return _extract_with_pymupdf(file_path)


def _convert(input_path: str, output_dir: str) -> None:
    """Thin wrapper around the OpenDataLoader Java call. Imported lazily so the
    module stays importable (and the rest of the app runs) without the package.
    This is the seam tests mock to avoid depending on Java."""
    import opendataloader_pdf

    opendataloader_pdf.convert(
        input_path,
        output_dir=output_dir,
        format="text",
        text_page_separator=_PAGE_SEPARATOR,
        quiet=True,
    )


def _extract_with_opendataloader(file_path: str) -> list[PageText]:
    source = Path(file_path).name
    with tempfile.TemporaryDirectory() as out_dir:
        _convert(file_path, out_dir)
        text_files = sorted(Path(out_dir).rglob("*.txt"))
        if not text_files:
            raise ExtractionError(
                f"OpenDataLoader produced no text output for '{source}'."
            )
        raw = text_files[0].read_text(encoding="utf-8", errors="replace")

    pages = _parse_pages(raw, source)
    if not any(page.text.strip() for page in pages):
        raise ExtractionError(f"OpenDataLoader extracted no text from '{source}'.")
    return pages


def _parse_pages(raw: str, source: str) -> list[PageText]:
    markers = list(_PAGE_MARKER.finditer(raw))
    if not markers:
        # No separators emitted: treat the whole output as a single page.
        return [PageText(1, raw.strip(), source, "opendataloader")]

    pages: list[PageText] = []
    for i, match in enumerate(markers):
        page_number = int(match.group(1))
        start = match.end()
        end = markers[i + 1].start() if i + 1 < len(markers) else len(raw)
        pages.append(
            PageText(page_number, raw[start:end].strip(), source, "opendataloader")
        )
    return pages


def _extract_with_pymupdf(file_path: str) -> list[PageText]:
    source = Path(file_path).name
    pages: list[PageText] = []
    with fitz.open(file_path) as doc:
        for index, page in enumerate(doc):
            pages.append(PageText(index + 1, page.get_text(), source, "pymupdf"))

    if not any(page.text.strip() for page in pages):
        raise ExtractionError(
            f"No extractable text found in '{source}' via PyMuPDF fallback. "
            f"It may be scanned or image-only."
        )
    return pages
