import html
import logging
import re

import httpx
from pydantic import ValidationError

from app.config import CONTACT_EMAIL
from app.schemas import Paper

logger = logging.getLogger(__name__)

CROSSREF_URL = "https://api.crossref.org/works"


def clean_abstract(raw: str | None) -> str | None:
    """Strip JATS/XML tags and HTML entities from Crossref text."""
    if not raw:
        return None
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^Abstract\b\s*[:.]?\s*", "", text, flags=re.IGNORECASE)
    return text or None


def parse_date(item: dict) -> str | None:
    """Keep the precision Crossref gives: YYYY, YYYY-MM, or YYYY-MM-DD."""
    for key in ("published", "issued", "published-online", "published-print"):
        parts = ((item.get(key) or {}).get("date-parts") or [[]])[0]
        parts = [p for p in parts if p is not None]
        if parts:
            return "-".join(
                f"{p:04d}" if i == 0 else f"{p:02d}" for i, p in enumerate(parts)
            )
    return None


def find_pdf_url(item: dict) -> str | None:
    for link in item.get("link") or []:
        if link.get("content-type") == "application/pdf" and link.get("URL"):
            return link["URL"]
    return None


def parse_papers(items: list[dict]) -> list[Paper]:
    """Convert Crossref journal articles into ARIA Paper objects."""
    papers = []

    for item in items:
        doi = (item.get("DOI") or "").strip()
        titles = item.get("title") or []
        title = clean_abstract(titles[0]) if titles else None
        if not doi or not title:
            continue

        authors = []
        for author in item.get("author") or []:
            name = author.get("name") or " ".join(
                part for part in (author.get("given"), author.get("family")) if part
            )
            if name.strip():
                authors.append(name.strip())

        try:
            papers.append(
                Paper(
                    id=doi,
                    doi=doi,
                    title=title,
                    authors=authors,
                    abstract=clean_abstract(item.get("abstract")),
                    published=parse_date(item),
                    url=item.get("URL") or f"https://doi.org/{doi}",
                    pdf_url=find_pdf_url(item),
                    source="crossref",
                    publisher=item.get("publisher") or None,
                    citation_count=item.get("is-referenced-by-count"),
                )
            )
        except ValidationError as exc:
            logger.warning("Skipping invalid Crossref record %s: %s", doi, exc)

    return papers


async def search_crossref(query: str, max_results: int = 5) -> list[Paper]:
    """Search Crossref for journal articles matching a research topic."""
    query = query.strip()
    if not query:
        return []
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20.")

    params = {
        "query.bibliographic": query,
        "filter": "type:journal-article,has-abstract:true",
        "rows": max_results,
        "select": (
            "DOI,title,author,abstract,published,issued,URL,link,"
            "publisher,is-referenced-by-count"
        ),
    }
    if CONTACT_EMAIL:
        params["mailto"] = CONTACT_EMAIL
    headers = {"User-Agent": f"ARIA-FYP/0.2 (mailto:{CONTACT_EMAIL})"}

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        response = await client.get(CROSSREF_URL, params=params, headers=headers)
        response.raise_for_status()

    return parse_papers(response.json()["message"]["items"])
