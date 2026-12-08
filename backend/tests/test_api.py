from fastapi.testclient import TestClient

from app.main import app


def test_search_route(monkeypatch):
    async def fake_search(query, per_source):
        from app.schemas import SearchResponse

        return SearchResponse(papers=[], failed_sources=[])

    monkeypatch.setattr("app.main.search_all_sources", fake_search)
    with TestClient(app) as client:
        response = client.get("/papers/search/all", params={"query": "bert"})
    assert response.status_code == 200
    assert response.json() == {"papers": [], "failed_sources": []}


def test_search_route_all_sources_fail(monkeypatch):
    async def fake_search(query, per_source):
        raise RuntimeError("all sources down")

    monkeypatch.setattr("app.main.search_all_sources", fake_search)
    with TestClient(app) as client:
        response = client.get("/papers/search/all", params={"query": "bert"})
    assert response.status_code == 503


def test_search_route_validates_query():
    with TestClient(app) as client:
        response = client.get("/papers/search/all", params={"query": "a"})
    assert response.status_code == 422


def test_summarize_requires_api_key(monkeypatch):
    monkeypatch.setattr("app.main.OPENAI_API_KEY", "")
    with TestClient(app) as client:
        response = client.post(
            "/papers/summarize",
            json={"id": "1", "title": "A paper", "source": "arxiv"},
        )
    assert response.status_code == 503


def test_summarize_success(monkeypatch):
    class FakeResponse:
        def json(self):
            return {"choices": [{"message": {"content": "A short summary."}}]}

    async def fake_request(*args, **kwargs):
        return FakeResponse()

    monkeypatch.setattr("app.main.OPENAI_API_KEY", "test-key")
    monkeypatch.setattr("app.main.request", fake_request)
    with TestClient(app) as client:
        response = client.post(
            "/papers/summarize",
            json={"id": "1", "title": "A paper", "source": "arxiv"},
        )
    assert response.status_code == 200
    assert response.json() == {"summary": "A short summary."}
