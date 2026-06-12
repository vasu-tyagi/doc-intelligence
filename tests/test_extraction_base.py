import pytest

from app.extraction.base import Extractor, PageText


def test_pagetext_holds_page_number_text_source_and_route():
    record = PageText(page_number=1, text="hello", source="doc.pdf", route="llama")
    assert record.page_number == 1
    assert record.text == "hello"
    assert record.source == "doc.pdf"
    assert record.route == "llama"


def test_extractor_cannot_be_instantiated_directly():
    # It is an interface: a concrete route must implement extract().
    with pytest.raises(TypeError):
        Extractor()


def test_concrete_extractor_returns_pagetext_records():
    class DummyExtractor(Extractor):
        route = "dummy"

        def extract(self, file_path: str) -> list[PageText]:
            return [
                PageText(page_number=1, text="page one", source=file_path, route=self.route)
            ]

    result = DummyExtractor().extract("sample.pdf")
    assert isinstance(result, list)
    assert len(result) == 1
    assert isinstance(result[0], PageText)
    assert result[0].page_number == 1
    assert result[0].source == "sample.pdf"
    assert result[0].route == "dummy"


def test_subclass_missing_extract_cannot_instantiate():
    class Incomplete(Extractor):
        route = "incomplete"

    with pytest.raises(TypeError):
        Incomplete()
