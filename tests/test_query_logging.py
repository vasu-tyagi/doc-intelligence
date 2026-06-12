import json
import logging

import pytest
from unittest.mock import MagicMock

from llama_index.core.schema import NodeWithScore, TextNode

from app.logging_config import (
    QUERY_LOGGER_NAME,
    configure_query_logging,
    log_query_record,
)
from app.query import answer_query


def _result(score, chunk_id="c1", page=1):
    node = TextNode(
        text="chunk text",
        metadata={"page_number": page, "chunk_id": chunk_id, "source": "d.pdf", "route": "llama"},
    )
    return NodeWithScore(node=node, score=score)


class _ListHandler(logging.Handler):
    def __init__(self):
        super().__init__()
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


@pytest.fixture
def captured():
    logger = logging.getLogger(QUERY_LOGGER_NAME)
    handler = _ListHandler()
    logger.addHandler(handler)
    yield handler
    logger.removeHandler(handler)


def test_answered_query_logs_all_five_fields(captured):
    llm = MagicMock()
    llm.chat.return_value.message.content = "an answer"

    answer_query(
        "a real question",
        index=object(),
        llm=llm,
        retrieve_fn=lambda q, i: [_result(0.80, "chunkA"), _result(0.62, "chunkB")],
    )

    assert len(captured.messages) == 1
    rec = json.loads(captured.messages[0])
    assert rec["query"] == "a real question"
    assert rec["retrieved_chunk_ids"] == ["chunkA", "chunkB"]
    assert rec["is_unknown"] is False
    assert isinstance(rec["latency_ms"], (int, float)) and rec["latency_ms"] >= 0
    assert rec["top_score"] == 0.80


def test_gated_unknown_query_is_logged_even_though_llm_not_called(captured):
    llm = MagicMock()

    res = answer_query(
        "off-topic question",
        index=object(),
        llm=llm,
        retrieve_fn=lambda q, i: [_result(0.10, "lowChunk")],  # below threshold
    )

    llm.chat.assert_not_called()
    assert res.is_unknown is True
    assert len(captured.messages) == 1  # still logged
    rec = json.loads(captured.messages[0])
    assert rec["query"] == "off-topic question"
    assert rec["is_unknown"] is True
    assert rec["retrieved_chunk_ids"] == ["lowChunk"]  # retrieved chunks recorded
    assert rec["top_score"] == 0.10
    assert rec["latency_ms"] >= 0


def test_no_results_query_is_logged(captured):
    llm = MagicMock()

    answer_query("q", index=object(), llm=llm, retrieve_fn=lambda q, i: [])

    rec = json.loads(captured.messages[0])
    assert rec["is_unknown"] is True
    assert rec["retrieved_chunk_ids"] == []
    assert rec["top_score"] is None


def test_configure_query_logging_writes_records_to_the_file(tmp_path):
    logger = logging.getLogger(QUERY_LOGGER_NAME)
    saved = logger.handlers[:]
    logger.handlers.clear()
    try:
        log_file = tmp_path / "queries.log"
        configure_query_logging(str(log_file))

        log_query_record(
            query="file question",
            retrieved_chunk_ids=["c1", "c2"],
            is_unknown=True,
            latency_seconds=0.0123,
            top_score=0.33,
        )
        for handler in logger.handlers:
            handler.flush()

        line = log_file.read_text().strip()
        rec = json.loads(line[line.index("{"):])  # drop the asctime prefix
        assert rec["query"] == "file question"
        assert rec["retrieved_chunk_ids"] == ["c1", "c2"]
        assert rec["is_unknown"] is True
        assert rec["top_score"] == 0.33
        assert rec["latency_ms"] == pytest.approx(12.3, abs=0.1)
    finally:
        logger.handlers.clear()
        for handler in saved:
            logger.addHandler(handler)
