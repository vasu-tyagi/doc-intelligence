import pytest

from app.extraction.base import ExtractionError, PageText
from app.extraction.llama_pdf import LlamaPDFExtractor


def test_extracts_text_and_preserves_page_numbers(make_pdf):
    path = make_pdf(["Alpha unique page one", "Bravo unique page two"])

    pages = LlamaPDFExtractor().extract(path)

    assert len(pages) == 2
    assert all(isinstance(p, PageText) for p in pages)
    assert pages[0].page_number == 1
    assert pages[1].page_number == 2
    assert "Alpha" in pages[0].text
    assert "Bravo" in pages[1].text


def test_preserves_source_filename_and_route(make_pdf):
    path = make_pdf(["only page"], name="report.pdf")

    pages = LlamaPDFExtractor().extract(path)

    assert pages[0].source == "report.pdf"
    assert pages[0].route == "llama"


def test_empty_extracted_text_raises_clear_error(make_pdf):
    path = make_pdf([""])  # blank page, no extractable text

    with pytest.raises(ExtractionError):
        LlamaPDFExtractor().extract(path)
