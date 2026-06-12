from app.extraction.base import PageText
from app.ingestion import _make_splitter, _page_for_offset, chunk_pages


def _pages(texts, source="doc.pdf", route="llama"):
    return [PageText(i + 1, t, source, route) for i, t in enumerate(texts)]


def test_splitter_uses_configured_size_and_overlap():
    splitter = _make_splitter()
    assert splitter.chunk_size == 800
    assert splitter.chunk_overlap == 100


def test_page_for_offset_returns_the_page_a_chunk_starts_in():
    # (start_offset, page_number) for three pages laid end to end.
    starts = [(0, 1), (50, 2), (120, 3)]
    assert _page_for_offset(10, starts) == 1
    assert _page_for_offset(49, starts) == 1
    assert _page_for_offset(50, starts) == 2  # exactly at page 2 start
    assert _page_for_offset(119, starts) == 2
    assert _page_for_offset(120, starts) == 3
    assert _page_for_offset(500, starts) == 3


def test_page_metadata_and_source_route_survive_chunking():
    nodes = chunk_pages(_pages(["Alpha one.", "Bravo two."], source="report.pdf", route="llama"))

    assert nodes  # produced at least one chunk
    for node in nodes:
        assert node.metadata["source"] == "report.pdf"
        assert node.metadata["route"] == "llama"
        assert node.metadata["page_number"] in {1, 2}
        assert node.metadata["chunk_id"]


def test_chunk_spanning_a_page_boundary_is_tagged_with_start_page():
    # Two short pages collapse into a single chunk that crosses the boundary.
    nodes = chunk_pages(_pages(["Alpha alpha alpha.", "Bravo bravo bravo."]))

    assert len(nodes) == 1
    content = nodes[0].get_content()
    assert "Alpha" in content and "Bravo" in content  # really spans both pages
    assert nodes[0].metadata["page_number"] == 1  # tagged with the START page


def test_long_page_splits_into_multiple_chunks():
    nodes = chunk_pages(_pages(["word " * 4000]))
    assert len(nodes) > 1
    # All chunks come from the single page, so all tagged page 1.
    assert all(n.metadata["page_number"] == 1 for n in nodes)


def test_chunk_ids_are_unique():
    nodes = chunk_pages(_pages(["word " * 4000]))
    chunk_ids = [n.metadata["chunk_id"] for n in nodes]
    node_ids = [n.id_ for n in nodes]
    assert len(set(chunk_ids)) == len(chunk_ids)
    assert len(set(node_ids)) == len(node_ids)


def test_a_chunk_starting_on_a_later_page_is_tagged_with_that_page():
    # Both pages are long enough to fill their own chunks. Any chunk whose start
    # offset falls within page 2 must be tagged page 2 (start-page semantics).
    # Note: a SHORT trailing page can instead be absorbed into the final page-1
    # chunk, which then correctly stays tagged page 1 because it starts there;
    # that is why page 2 here is large enough to begin its own chunk.
    page1 = "word " * 4000
    page2 = "Distinctzeta " * 1000
    page2_start = len(page1) + 1  # +1 for the "\n" page joiner

    nodes = chunk_pages(_pages([page1, page2]))

    started_on_page2 = [n for n in nodes if n.start_char_idx >= page2_start]
    assert started_on_page2, "expected at least one chunk that starts on page 2"
    assert all(n.metadata["page_number"] == 2 for n in started_on_page2)
