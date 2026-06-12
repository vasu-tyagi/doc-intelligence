"""Ingestion: turn extracted pages into chunked LlamaIndex nodes.

Pages are concatenated into one text stream so chunks can span page boundaries
(short pages merge into richer chunks). Each chunk is tagged with the page it
STARTS in, recovered from the node's `start_char_idx` against the page offset map.
Embedding and ChromaDB storage are added in Task 7.
"""

from pathlib import Path
from uuid import uuid4

from llama_index.core import Document
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import TextNode

from app.config import settings
from app.extraction.base import PageText

# Single character joiner between pages in the combined stream.
_PAGE_JOINER = "\n"


def _make_splitter() -> SentenceSplitter:
    return SentenceSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )


def _page_for_offset(offset: int, page_starts: list[tuple[int, int]]) -> int:
    """Return the page number a chunk starting at `offset` belongs to: the last
    page whose start offset is at or before `offset` (start-page semantics)."""
    page_number = page_starts[0][1]
    for start, number in page_starts:
        if start <= offset:
            page_number = number
        else:
            break
    return page_number


def chunk_pages(pages: list[PageText]) -> list[TextNode]:
    if not pages:
        return []

    source = pages[0].source
    route = pages[0].route

    # Build the combined stream and record where each page begins in it.
    parts: list[str] = []
    page_starts: list[tuple[int, int]] = []
    cursor = 0
    for index, page in enumerate(pages):
        page_starts.append((cursor, page.page_number))
        parts.append(page.text)
        cursor += len(page.text)
        if index < len(pages) - 1:
            parts.append(_PAGE_JOINER)
            cursor += len(_PAGE_JOINER)
    combined = "".join(parts)

    nodes = _make_splitter().get_nodes_from_documents([Document(text=combined)])

    # Unique-per-ingestion prefix so re-ingesting the same file cannot collide.
    run_id = uuid4().hex[:8]
    stem = Path(source).stem
    for index, node in enumerate(nodes):
        start = node.start_char_idx if node.start_char_idx is not None else 0
        chunk_id = f"{stem}-{run_id}-c{index:04d}"
        node.id_ = chunk_id
        node.metadata = {
            "page_number": _page_for_offset(start, page_starts),
            "source": source,
            "route": route,
            "chunk_id": chunk_id,
        }

    return nodes
