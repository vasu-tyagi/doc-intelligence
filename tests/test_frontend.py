from pathlib import Path

import pytest

INDEX = Path(__file__).resolve().parent.parent / "static" / "index.html"


@pytest.fixture(scope="module")
def html():
    assert INDEX.exists(), "static/index.html is missing"
    return INDEX.read_text(encoding="utf-8")


def test_has_pdf_file_input(html):
    assert 'type="file"' in html
    assert 'accept=".pdf' in html  # restricted to PDF (covers ".pdf,application/pdf")


def test_has_extraction_route_toggle_with_llama_default(html):
    assert 'value="llama"' in html
    assert 'value="opendataloader"' in html
    # The llama radio is the checked default.
    llama_pos = html.index('value="llama"')
    snippet = html[llama_pos - 200 : llama_pos + 200]
    assert "checked" in snippet


def test_has_upload_button_and_status_area(html):
    assert 'id="upload-button"' in html
    assert 'id="upload-status"' in html


def test_has_question_input_and_ask_button(html):
    assert 'id="question-input"' in html
    assert 'id="ask-button"' in html


def test_has_answer_and_citation_areas(html):
    assert 'id="answer-area"' in html
    assert 'id="citations"' in html


def test_talks_to_the_api_endpoints(html):
    assert "/upload" in html
    assert "/query" in html


def test_question_input_starts_disabled_until_ingestion(html):
    # Questions are prevented before a document is ingested.
    qpos = html.index('id="question-input"')
    snippet = html[qpos - 300 : qpos + 300]
    assert "disabled" in snippet


def test_has_loading_indicator(html):
    assert 'id="answer-loading"' in html
    assert "Searching the document" in html


def test_has_error_notice_area(html):
    assert 'id="answer-notice"' in html


def test_has_friendly_error_messages(html):
    assert "please try again in a moment" in html  # 503 / busy model
    assert "Something went wrong, please try again" in html  # generic fallback


def test_upload_button_shows_indexing_state(html):
    assert "Indexing" in html
