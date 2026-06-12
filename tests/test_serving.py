from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_serves_the_index_page():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "AI Document Intelligence" in resp.text
    assert 'id="question-input"' in resp.text


def test_health_still_works_alongside_root():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
