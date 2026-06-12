from llama_index.core.embeddings import MockEmbedding

from app import ingestion as ing
from app.extraction.base import PageText
from app.ingestion import build_embed_model, chunk_pages, index_nodes


def _pages(texts, source="doc.pdf", route="llama"):
    return [PageText(i + 1, t, source, route) for i, t in enumerate(texts)]


def _fake_embed():
    # Deterministic local embeddings, no API call.
    return MockEmbedding(embed_dim=8)


def test_chroma_receives_text_and_required_metadata():
    nodes = chunk_pages(
        _pages(["Alpha alpha.", "Bravo bravo."], source="report.pdf", route="opendataloader")
    )

    _, collection = index_nodes(nodes, embed_model=_fake_embed(), collection_name="meta-test")

    assert collection.count() == len(nodes)
    got = collection.get(include=["metadatas", "documents"])
    assert got["documents"][0].strip() != ""  # chunk text stored
    meta = got["metadatas"][0]
    assert meta["page_number"] in {1, 2}
    assert meta["source"] == "report.pdf"
    assert meta["route"] == "opendataloader"
    assert meta["chunk_id"] == got["ids"][0]


def test_chunk_id_is_used_as_the_chroma_id():
    nodes = chunk_pages(_pages(["word " * 4000]))

    _, collection = index_nodes(nodes, embed_model=_fake_embed(), collection_name="id-test")

    got = collection.get()
    assert sorted(got["ids"]) == sorted(n.metadata["chunk_id"] for n in nodes)


def test_build_embed_model_uses_configured_model_and_key(monkeypatch):
    captured = {}

    class FakeEmbed:
        def __init__(self, model_name=None, api_key=None, **kwargs):
            captured["model_name"] = model_name
            captured["api_key"] = api_key

    monkeypatch.setattr(ing, "GoogleGenAIEmbedding", FakeEmbed)
    monkeypatch.setattr(ing.settings, "gemini_api_key", "test-key")

    build_embed_model()

    assert captured["model_name"] == "gemini-embedding-001"
    assert captured["api_key"] == "test-key"


def test_reindexing_replaces_previous_document_session_local():
    # A new ingestion into the same collection replaces the prior document rather
    # than appending: single-document, session-local semantics.
    a = chunk_pages(_pages(["Alpha only."], source="a.pdf"))
    b = chunk_pages(_pages(["Bravo only."], source="b.pdf"))

    index_nodes(a, embed_model=_fake_embed(), collection_name="replace-test")
    _, cb = index_nodes(b, embed_model=_fake_embed(), collection_name="replace-test")

    sources = {m["source"] for m in cb.get(include=["metadatas"])["metadatas"]}
    assert sources == {"b.pdf"}
