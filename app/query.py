"""Query service: retrieval, the score gate, and the context-only LLM answer.

The PRIMARY "I don't know" mechanism is the retrieval score gate: if the top
retrieved similarity is below the configured threshold, the LLM is NOT called and
a canned response is returned. The system prompt is a second layer, not the
primary gate. Retrieval scores are oriented higher = more similar (verified
against the live embedding model).
"""

import logging
from dataclasses import dataclass
from typing import Callable, Optional

from llama_index.core.llms import ChatMessage, MessageRole
from llama_index.core.schema import NodeWithScore
from llama_index.llms.google_genai import GoogleGenAI

from app.config import settings

logger = logging.getLogger(__name__)

UNKNOWN_ANSWER = "I couldn't find this in the document."

SYSTEM_PROMPT = (
    "You are a document question-answering assistant. Answer the user's question "
    "using ONLY the provided context from the document. If the answer is not "
    "contained in the context, say you cannot find it in the document. Do not use "
    "any outside knowledge. Be concise."
)


@dataclass
class Citation:
    page_number: int
    chunk_id: str


@dataclass
class QueryResult:
    answer: str
    is_unknown: bool
    top_score: Optional[float]
    citations: list[Citation]
    chunk_ids: list[str]


def build_llm() -> GoogleGenAI:
    """Gemini Flash LLM from settings/.env."""
    return GoogleGenAI(model=settings.llm_model, api_key=settings.gemini_api_key)


def retrieve(question: str, index, top_k: Optional[int] = None) -> list[NodeWithScore]:
    top_k = top_k or settings.top_k
    return index.as_retriever(similarity_top_k=top_k).retrieve(question)


def _top_score(results: list[NodeWithScore]) -> Optional[float]:
    if not results or results[0].score is None:
        return None
    return results[0].score


def answer_query(
    question: str,
    index,
    llm=None,
    retrieve_fn: Callable[[str, object], list[NodeWithScore]] = retrieve,
) -> QueryResult:
    results = retrieve_fn(question, index)
    top_score = _top_score(results)

    # PRIMARY gate: no usable retrieval or top score below threshold -> do not
    # call the LLM. Log the score either way so the threshold can be tuned.
    if top_score is None or top_score < settings.score_threshold:
        logger.info(
            "query gated as unknown | top_score=%s threshold=%s | %r",
            top_score,
            settings.score_threshold,
            question,
        )
        return QueryResult(UNKNOWN_ANSWER, True, top_score, [], [])

    context = "\n\n".join(
        f"[page {r.node.metadata.get('page_number')}] {r.node.get_content()}"
        for r in results
    )
    messages = [
        ChatMessage(role=MessageRole.SYSTEM, content=SYSTEM_PROMPT),
        ChatMessage(
            role=MessageRole.USER,
            content=f"Context:\n{context}\n\nQuestion: {question}",
        ),
    ]

    llm = llm or build_llm()
    response = llm.chat(messages)
    answer = response.message.content

    citations = [
        Citation(r.node.metadata.get("page_number"), r.node.metadata.get("chunk_id"))
        for r in results
    ]
    logger.info(
        "query answered | top_score=%s pages=%s | %r",
        top_score,
        [c.page_number for c in citations],
        question,
    )
    return QueryResult(answer, False, top_score, citations, [c.chunk_id for c in citations])
