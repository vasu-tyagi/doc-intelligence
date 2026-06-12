"""Shared page-text data shape and the extraction interface.

Every extraction route (LlamaIndex, OpenDataLoader, PyMuPDF fallback) returns the
same `list[PageText]` so the rest of the pipeline never depends on which route ran.
This module is intentionally not wired to upload yet.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


class ExtractionError(Exception):
    """Raised when a route cannot produce usable text from a file, for example a
    scanned or image-only PDF with no extractable text. Shared by all routes."""


@dataclass
class PageText:
    """One page of extracted text plus the metadata the pipeline needs to keep.

    page_number: 1-based page number, preserved through chunking into citations.
    text: the extracted text for that page.
    source: the source filename the text came from.
    route: which extraction route produced it (e.g. "llama", "pymupdf").
    """

    page_number: int
    text: str
    source: str
    route: str


class Extractor(ABC):
    """Interface every extraction route implements.

    Subclasses set `route` to their label and implement `extract`, returning the
    shared `PageText` shape so callers stay route-agnostic.
    """

    route: str

    @abstractmethod
    def extract(self, file_path: str) -> list[PageText]:
        """Extract text per page from the file at `file_path`."""
        raise NotImplementedError
