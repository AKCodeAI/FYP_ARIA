import pytest

from app.schemas import Paper
from app.tools import paper_search


def make(source, title):
    return Paper(id=f"{source}-1", title=title, source=source)


async def ok_arxiv(query, n):
    return [make("arxiv", "Paper A")]


async def ok_openalex(query, n):
    return [make("openalex", "Paper B")]


async def broken(query, n):
    raise RuntimeError("source is down")


@pytest.fixture(autouse=True)
def clear_cache():
    paper_search._cache.clear()


async def test_one_source_fails_others_still_return(monkeypatch):
    monkeypatch.setattr(paper_search, "SOURCES", (
        ("arxiv", ok_arxiv), ("crossref", broken), ("openalex", ok_openalex),
    ))
    result = await paper_search.search_papers("bert", 5)
    assert len(result.papers) == 2
    assert result.failed_sources == ["crossref"]


async def test_all_sources_fail_raises(monkeypatch):
    monkeypatch.setattr(paper_search, "SOURCES", (
        ("arxiv", broken), ("crossref", broken), ("openalex", broken),
    ))
    with pytest.raises(RuntimeError):
        await paper_search.search_papers("bert", 5)


async def test_partial_results_are_not_cached(monkeypatch):
    monkeypatch.setattr(paper_search, "SOURCES", (
        ("arxiv", ok_arxiv), ("crossref", broken),
    ))
    await paper_search.search_papers("bert", 5)
    assert paper_search._cache == {}


async def test_empty_query_returns_nothing():
    result = await paper_search.search_papers("   ", 5)
    assert result.papers == []


async def test_bad_per_source_rejected():
    with pytest.raises(ValueError):
        await paper_search.search_papers("bert", 0)
