from app.tools import arxiv, crossref, openalex

ARXIV_XML = """<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2203.03616v1</id>
    <title>Test   Paper</title>
    <summary> An abstract. </summary>
    <published>2022-02-19T14:48:22Z</published>
    <author><name>Ada Lovelace</name></author>
    <arxiv:doi>10.1/abc</arxiv:doi>
  </entry>
</feed>"""


def test_arxiv_parser():
    paper = arxiv.parse_papers(ARXIV_XML)[0]
    assert paper.id == "2203.03616v1"
    assert paper.title == "Test Paper"
    assert paper.doi == "10.1/abc"
    assert str(paper.pdf_url) == "https://arxiv.org/pdf/2203.03616v1"
    assert paper.is_open_access is True


def test_arxiv_query_uses_each_word():
    assert arxiv.build_query("AI in healthcare") == (
        "all:AI AND all:in AND all:healthcare"
    )


def test_crossref_abstract_cleaning():
    raw = "<jats:title>Abstract</jats:title><jats:p>Real text.</jats:p>"
    assert crossref.clean_abstract(raw) == "Real text."
    assert crossref.clean_abstract(None) is None


def test_crossref_keeps_words_that_start_with_abstract():
    assert crossref.clean_abstract("<jats:p>Abstraction is useful.</jats:p>") == (
        "Abstraction is useful."
    )


def test_crossref_parser_skips_records_without_title():
    items = [
        {"DOI": "10.1/a", "title": ["Good Paper"], "abstract": "<jats:p>Hi</jats:p>"},
        {"DOI": "10.1/b", "title": []},
    ]
    papers = crossref.parse_papers(items)
    assert len(papers) == 1
    assert papers[0].abstract == "Hi"


def test_openalex_abstract_rebuild():
    index = {"world": [1], "Hello": [0]}
    assert openalex.restore_abstract(index) == "Hello world"
    assert openalex.restore_abstract(None) is None


def test_openalex_pdf_filter():
    page_only = {"best_oa_location": {"pdf_url": "https://doi.org/10.1/x"}}
    real_pdf = {"best_oa_location": {"pdf_url": "https://site.org/paper.pdf"}}
    assert openalex.pick_pdf_url(page_only) is None
    assert openalex.pick_pdf_url(real_pdf) == "https://site.org/paper.pdf"
    assert openalex.pick_pdf_url({}) is None
