from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from llama_index.core.schema import NodeWithScore, TextNode

from app.config import settings
from app.query import UNKNOWN_ANSWER, answer_query


def _result(score, page=1, chunk_id="doc-c0001", text="some chunk text"):
    node = TextNode(
        text=text,
        metadata={
            "page_number": page,
            "chunk_id": chunk_id,
            "source": "doc.pdf",
            "route": "llama",
        },
    )
    return NodeWithScore(node=node, score=score)


def _llm_returning(text):
    llm = MagicMock()
    llm.chat.return_value.message.content = text
    return llm


def test_in_document_question_returns_answer_with_citation():
    results = [_result(0.80, page=2, chunk_id="doc-c0002", text="The tower is 330m tall.")]
    llm = _llm_returning("It is 330 meters tall.")

    res = answer_query("How tall is it?", index=object(), llm=llm, retrieve_fn=lambda q, i: results)

    assert res.is_unknown is False
    assert res.answer == "It is 330 meters tall."
    assert res.top_score == 0.80
    assert res.citations[0].page_number == 2
    assert res.citations[0].chunk_id == "doc-c0002"
    assert res.chunk_ids == ["doc-c0002"]
    llm.chat.assert_called_once()


def test_off_document_question_returns_canned_response_without_calling_llm():
    results = [_result(0.10)]  # below the 0.5 threshold
    llm = MagicMock()

    res = answer_query("unrelated question", index=object(), llm=llm, retrieve_fn=lambda q, i: results)

    assert res.is_unknown is True
    assert res.answer == UNKNOWN_ANSWER
    assert res.top_score == 0.10
    assert res.citations == []
    llm.chat.assert_not_called()  # PRIMARY gate: no LLM call


def test_no_retrieval_results_returns_canned_response_without_llm():
    llm = MagicMock()

    res = answer_query("anything", index=object(), llm=llm, retrieve_fn=lambda q, i: [])

    assert res.is_unknown is True
    assert res.answer == UNKNOWN_ANSWER
    assert res.top_score is None
    llm.chat.assert_not_called()


def test_score_equal_to_threshold_passes_the_gate():
    results = [_result(settings.score_threshold, chunk_id="doc-c0003")]
    llm = _llm_returning("answer from context")

    res = answer_query("q", index=object(), llm=llm, retrieve_fn=lambda q, i: results)

    assert res.is_unknown is False
    llm.chat.assert_called_once()


def test_citations_cover_all_retrieved_chunks():
    results = [
        _result(0.70, page=1, chunk_id="a"),
        _result(0.65, page=3, chunk_id="b"),
    ]
    llm = _llm_returning("combined answer")

    res = answer_query("q", index=object(), llm=llm, retrieve_fn=lambda q, i: results)

    assert [(c.page_number, c.chunk_id) for c in res.citations] == [(1, "a"), (3, "b")]
    assert res.chunk_ids == ["a", "b"]


def test_query_endpoint_without_document_returns_400():
    from app import state
    from app.main import app

    state.session.index = None  # no document ingested
    client = TestClient(app)

    resp = client.post("/query", json={"question": "hello"})

    assert resp.status_code == 400
