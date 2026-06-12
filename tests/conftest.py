import fitz  # PyMuPDF, used here only to build test PDFs
import pytest


@pytest.fixture
def make_pdf(tmp_path):
    """Factory that writes a small PDF from a list of per-page text strings.

    Pass an empty string for a page to leave it blank (no extractable text).
    Returns the path to the written file.
    """

    def _make(pages, name="sample.pdf"):
        doc = fitz.open()
        for text in pages:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        path = tmp_path / name
        doc.save(str(path))
        doc.close()
        return str(path)

    return _make
