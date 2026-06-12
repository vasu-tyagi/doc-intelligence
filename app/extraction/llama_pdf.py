"""Default extraction route: LlamaIndex's built-in PDF reader.

Returns one PageText per page, preserving 1-based page numbers from the reader's
`page_label` metadata so citations stay accurate.
"""

from pathlib import Path

from llama_index.readers.file import PDFReader

from app.extraction.base import Extractor, ExtractionError, PageText


class LlamaPDFExtractor(Extractor):
    route = "llama"

    def extract(self, file_path: str) -> list[PageText]:
        documents = PDFReader().load_data(file=Path(file_path))
        source = Path(file_path).name

        pages: list[PageText] = []
        for index, document in enumerate(documents):
            pages.append(
                PageText(
                    page_number=self._page_number(document, index),
                    text=document.text,
                    source=source,
                    route=self.route,
                )
            )

        if not any(page.text.strip() for page in pages):
            raise ExtractionError(
                f"No extractable text found in '{source}'. It may be scanned or "
                f"image-only; try the complex extraction route."
            )

        return pages

    @staticmethod
    def _page_number(document, index: int) -> int:
        """Use the reader's 1-based page_label when present, else fall back to the
        document's position."""
        label = document.metadata.get("page_label")
        if label is not None:
            try:
                return int(label)
            except (TypeError, ValueError):
                pass
        return index + 1
