"""Per-query file logging.

Logs exactly one JSON record per query with the required fields: the user query,
the retrieved chunk IDs, the unknown-answer flag, the latency from query to
answer, and the top similarity score. Gated "I don't know" queries are logged the
same way, since those are the records we most want.
"""

import json
import logging

from app.config import settings

QUERY_LOGGER_NAME = "doc_intelligence.query"

query_logger = logging.getLogger(QUERY_LOGGER_NAME)
query_logger.setLevel(logging.INFO)
# Do not propagate to the root logger; this is a dedicated query record stream.
query_logger.propagate = False


def configure_query_logging(log_file: str | None = None) -> logging.Logger:
    """Attach a file handler writing query records to `log_file`. Idempotent for a
    given file so repeated calls (e.g. app startup) do not duplicate handlers."""
    log_file = log_file or settings.log_file

    for handler in query_logger.handlers:
        if getattr(handler, "_query_log_file", None) == log_file:
            return query_logger

    handler = logging.FileHandler(log_file)
    handler._query_log_file = log_file  # tag for idempotency
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    query_logger.addHandler(handler)
    return query_logger


def log_query_record(
    query: str,
    retrieved_chunk_ids: list[str],
    is_unknown: bool,
    latency_seconds: float,
    top_score: float | None,
) -> None:
    record = {
        "query": query,
        "retrieved_chunk_ids": list(retrieved_chunk_ids),
        "is_unknown": is_unknown,
        "latency_ms": round(latency_seconds * 1000, 2),
        "top_score": top_score,
    }
    query_logger.info(json.dumps(record))
