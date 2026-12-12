import logging
import xml.etree.ElementTree as ET

import httpx
from pydantic import ValidationError

from app.config import CONTACT_EMAIL
from app.schemas import Paper

logger = logging.getLogger(__name__)

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def _text(el) -> str:
    return " ".join("".join(el.itertext()).split()) if el is not None else ""


def parse_papers(xml_content: str) -> list[Paper]:
    root = ET.fromstring(xml_content)
    papers = []

    for art in root.findall("PubmedArticle"):
        cit = art.find("MedlineCitation")
        article = cit.find("Article") if cit is not None else None
        if cit is None or article is None:
            continue

        pmid = _text(cit.find("PMID"))
        title = _text(article.find("ArticleTitle")).rstrip(".")
        if not pmid or not title:
            continue

        parts = []
        for node in article.findall("Abstract/AbstractText"):
            text = _text(node)
            if text:
                label = node.get("Label")
                parts.append(f"{label}: {text}" if label else text)

        authors = []
        for a in article.findall("AuthorList/Author"):
            name = f"{_text(a.find('ForeName'))} {_text(a.find('LastName'))}".strip()
            name = name or _text(a.find("CollectiveName"))
            if name:
                authors.append(name)

        doi = None
        for aid in art.findall("PubmedData/ArticleIdList/ArticleId"):
            if aid.get("IdType") == "doi":
                doi = _text(aid) or None

        published = None
        date = article.find("ArticleDate")
        if date is not None:
            pieces = [_text(date.find(k)) for k in ("Year", "Month", "Day")]
            published = "-".join(p.zfill(2) if i else p for i, p in enumerate(pieces) if p) or None
        if not published:
            published = _text(article.find("Journal/JournalIssue/PubDate/Year")) or None

        try:
            papers.append(
                Paper(
                    id=f"pubmed:{pmid}",
                    title=title,
                    source="pubmed",
                    authors=authors,
                    abstract=" ".join(parts) or None,
                    published=published,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                    doi=doi,
                    publisher=_text(article.find("Journal/Title")) or None,
                )
            )
        except ValidationError as exc:
            logger.warning("Skipping invalid PubMed record %s: %s", pmid, exc)
    return papers


async def search_pubmed(query: str, max_results: int = 5) -> list[Paper]:
    """Search PubMed: one call finds the IDs, one call fetches the records."""
    query = query.strip()
    if not query:
        return []
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20.")

    common = {"tool": "ARIA-FYP", "email": CONTACT_EMAIL}

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        search = await client.get(
            ESEARCH_URL,
            params={
                **common,
                "db": "pubmed",
                "term": query,
                "retmax": max_results,
                "retmode": "json",
                "sort": "relevance",
            },
        )
        search.raise_for_status()
        ids = search.json()["esearchresult"]["idlist"]
        if not ids:
            return []

        fetch = await client.get(
            EFETCH_URL,
            params={**common, "db": "pubmed", "id": ",".join(ids), "retmode": "xml"},
        )
        fetch.raise_for_status()

    return parse_papers(fetch.text)
