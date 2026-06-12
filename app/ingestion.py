"""Ingestion: turn extracted pages into chunked LlamaIndex nodes.

Pages are concatenated into one text stream so chunks can span page boundaries
(short pages merge into richer chunks). Each chunk is tagged with the page it
STARTS in, recovered from the node's `start_char_idx` against the page offset map.
Embedding and ChromaDB storage are added in Task 7.
"""

from pathlib import Path
from uuid import uuid4

import chromadb
from chromadb.api.models.Collection import Collection
from llama_index.core import Document, StorageContext, VectorStoreIndex
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import TextNode
from llama_index.embeddings.google_genai import GoogleGenAIEmbedding
from llama_index.vector_stores.chroma import ChromaVectorStore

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


def build_embed_model() -> GoogleGenAIEmbedding:
    """Gemini embeddings (gemini-embedding-001) using the key from settings/.env."""
    return GoogleGenAIEmbedding(
        model_name=settings.embedding_model,
        api_key=settings.gemini_api_key,
    )


def index_nodes(
    nodes: list[TextNode],
    embed_model: BaseEmbedding | None = None,
    collection_name: str | None = None,
) -> tuple[VectorStoreIndex, Collection]:
    """Embed nodes and store them in a session-local (in-memory) ChromaDB
    collection with inline metadata. Returns the index (for querying) and the
    collection (for inspection/logging). Tests pass a fake embed_model.
    """
    embed_model = embed_model or build_embed_model()
    collection_name = collection_name or settings.chroma_collection_name

    # EphemeralClient keeps storage in memory for the process lifetime: no
    # persistence beyond the session, per the spec. Note ChromaDB's in-memory
    # client is a process-wide singleton, so the named collection persists across
    # calls. Clear it first so a new ingestion REPLACES the previous document
    # (single-document session) rather than appending.
    client = chromadb.EphemeralClient()
    collection = client.get_or_create_collection(collection_name)
    existing_ids = collection.get()["ids"]
    if existing_ids:
        collection.delete(ids=existing_ids)
    vector_store = ChromaVectorStore(chroma_collection=collection)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    index = VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        embed_model=embed_model,
    )
    return index, collection
