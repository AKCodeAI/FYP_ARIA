from app.schemas import Paper
from app.services.dedupe import dedupe_and_merge


def paper(source, title="Same Title", **kw):
    return Paper(id=f"{source}-1", title=title, source=source, **kw)


def test_same_doi_merges():
    a = paper("crossref", title="Title One", doi="10.1/x")
    b = paper("openalex", title="Different Wording", doi="10.1/X")
    out = dedupe_and_merge([a, b])
    assert len(out) == 1
    assert out[0].source == "crossref+openalex"


def test_same_title_and_author_merges_without_doi():
    a = paper("arxiv", authors=["Ann Lee"])
    b = paper("openalex", authors=["Ann Lee"], doi="10.1/y")
    out = dedupe_and_merge([a, b])
    assert len(out) == 1
    assert out[0].doi == "10.1/y"


def test_same_title_different_authors_stay_separate():
    a = paper("arxiv", authors=["Ann Lee"])
    b = paper("openalex", authors=["Bob Kim"])
    assert len(dedupe_and_merge([a, b])) == 2


def test_merge_rules():
    a = paper("arxiv", authors=["Ann Lee"], abstract="short",
              citation_count=3, is_open_access=True,
              pdf_url="https://arxiv.org/pdf/1")
    b = paper("openalex", authors=["Ann Lee"], abstract="a much longer abstract",
              citation_count=24, is_open_access=False)
    merged = dedupe_and_merge([a, b])[0]
    assert merged.abstract == "a much longer abstract"
    assert merged.citation_count == 24
    assert merged.is_open_access is True
    assert str(merged.pdf_url) == "https://arxiv.org/pdf/1"


def test_unrelated_papers_stay_separate():
    a = paper("arxiv", title="Paper A")
    b = paper("openalex", title="Paper B")
    assert len(dedupe_and_merge([a, b])) == 2
