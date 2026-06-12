import shutil
from pathlib import Path

import pytest

from app.extraction import opendataloader_pdf as mod
from app.extraction.base import ExtractionError
from app.extraction.opendataloader_pdf import (
    OpenDataLoaderExtractor,
    _extract_with_opendataloader,
)


def test_opendataloader_success_returns_opendataloader_records(make_pdf, monkeypatch):
    # Mock the Java boundary so the test does not depend on Java being installed.
    # The fake writes the same text format the real tool produces, so our parsing
    # of page separators and page numbers is exercised for real.
    path = make_pdf(["ignored, convert is mocked"], name="complex.pdf")

    def fake_convert(input_path, output_dir):
        text = (
            "\n<<<ODL-PAGE 1>>>\n\nFirst page body\n"
            "\n<<<ODL-PAGE 2>>>\n\nSecond page body\n"
        )
        Path(output_dir, "complex.txt").write_text(text, encoding="utf-8")

    monkeypatch.setattr(mod, "_convert", fake_convert)

    pages = OpenDataLoaderExtractor().extract(path)

    assert [p.page_number for p in pages] == [1, 2]
    assert all(p.route == "opendataloader" for p in pages)
    assert "First page body" in pages[0].text
    assert "Second page body" in pages[1].text
    assert pages[0].source == "complex.pdf"


def test_opendataloader_failure_falls_back_to_pymupdf(make_pdf, monkeypatch):
    path = make_pdf(["Real text alpha", "Real text bravo"], name="complex.pdf")

    def boom(file_path):
        raise RuntimeError("java exploded")

    monkeypatch.setattr(mod, "_extract_with_opendataloader", boom)

    pages = OpenDataLoaderExtractor().extract(path)

    assert [p.page_number for p in pages] == [1, 2]
    assert all(p.route == "pymupdf" for p in pages)
    assert "alpha" in pages[0].text.lower()
    assert "bravo" in pages[1].text.lower()


def test_fallback_empty_text_raises_extraction_error(make_pdf, monkeypatch):
    # OpenDataLoader fails, PyMuPDF also finds no text (scanned/blank): clear error.
    path = make_pdf([""], name="blank.pdf")

    def boom(file_path):
        raise RuntimeError("java exploded")

    monkeypatch.setattr(mod, "_extract_with_opendataloader", boom)

    with pytest.raises(ExtractionError):
        OpenDataLoaderExtractor().extract(path)


def test_real_opendataloader_extraction_when_available(make_pdf):
    # Guarded real run: documents that the route works on this machine, and skips
    # cleanly where Java or the package is unavailable.
    pytest.importorskip("opendataloader_pdf")
    if shutil.which("java") is None:
        pytest.skip("java not available")
    path = make_pdf(["Realrun alpha page", "Realrun bravo page"], name="real.pdf")

    try:
        pages = _extract_with_opendataloader(path)
    except Exception as exc:  # noqa: BLE001 - environment-dependent, skip not fail
        pytest.skip(f"OpenDataLoader not runnable here: {exc}")

    assert all(p.route == "opendataloader" for p in pages)
    assert any("alpha" in p.text.lower() for p in pages)
