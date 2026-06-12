import pytest
from fastapi.testclient import TestClient
from llama_index.core.embeddings import MockEmbedding

from app.main import app, get_embed_model


@pytest.fixture
def client(make_pdf):
    # Inject deterministic local embeddings so the endpoint does not hit Gemini.
    app.dependency_overrides[get_embed_model] = lambda: MockEmbedding(embed_dim=8)
    yield TestClient(app)
    app.dependency_overrides.clear()


def _upload(client, path, filename, content_type="application/pdf", route="llama"):
    with open(path, "rb") as fh:
        return client.post(
            "/upload",
            files={"file": (filename, fh, content_type)},
            data={"route": route},
        )


def test_successful_upload_returns_status_and_chunk_count(client, make_pdf):
    path = make_pdf(["Alpha page one text.", "Bravo page two text."], name="doc.pdf")

    resp = _upload(client, path, "doc.pdf")

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["filename"] == "doc.pdf"
    assert body["route"] == "llama"
    assert body["pages"] == 2
    assert body["chunk_count"] >= 1


def test_non_pdf_file_is_rejected_with_400(client, make_pdf, tmp_path):
    txt = tmp_path / "notes.txt"
    txt.write_text("just some text")

    resp = _upload(client, str(txt), "notes.txt", content_type="text/plain")

    assert resp.status_code == 400


def test_empty_text_pdf_fails_with_400(client, make_pdf):
    path = make_pdf([""], name="blank.pdf")  # blank page, no extractable text

    resp = _upload(client, path, "blank.pdf")

    assert resp.status_code == 400


def test_route_defaults_to_llama_when_not_provided(client, make_pdf):
    path = make_pdf(["Some content here."], name="doc.pdf")

    with open(path, "rb") as fh:
        resp = client.post("/upload", files={"file": ("doc.pdf", fh, "application/pdf")})

    assert resp.status_code == 200
    assert resp.json()["route"] == "llama"


def test_invalid_route_is_rejected_with_400(client, make_pdf):
    path = make_pdf(["Some content here."], name="doc.pdf")

    resp = _upload(client, path, "doc.pdf", route="bogus")

    assert resp.status_code == 400
