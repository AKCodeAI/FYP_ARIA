import html
import logging
import re

import httpx
from pydantic import ValidationError

from app.config import CONTACT_EMAIL
from app.schemas import Paper

logger = logging.getLogger(__name__)

EUROPEPMC_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"


def clean_text(raw: str | None) -> str | None:
    """Strip tags and entities from titles and abstracts."""
    if not raw:
        return None
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def parse_authors(item: dict) -> list[str]:
    names = []
    for a in (item.get("authorList") or {}).get("author") or []:
        first, last = a.get("firstName"), a.get("lastName")
        name = f"{first} {last}" if first and last else a.get("fullName")
        if name and name.strip():
            names.append(name.strip())
    if not names and item.get("authorString"):
        names = [n.strip().rstrip(".") for n in item["authorString"].split(",") if n.strip()]
    return names


def pick_pdf_url(item: dict) -> str | None:
    links = (item.get("fullTextUrlList") or {}).get("fullTextUrl") or []
    for link in links:
        if (
            link.get("documentStyle") == "pdf"
            and link.get("availability") in ("Open access", "Free")
            and link.get("url")
        ):
            return link["url"]
    pmcid = item.get("pmcid")
    if pmcid and item.get("isOpenAccess") == "Y":
        return f"https://europepmc.org/articles/{pmcid}?pdf=render"
    return None


def parse_papers(items: list[dict]) -> list[Paper]:
    papers = []
    for item in items:
        source, ext_id = item.get("source"), item.get("id")
        title = clean_text(item.get("title"))
        if not source or not ext_id or not title:
            continue

        flag = item.get("isOpenAccess")
        journal = ((item.get("journalInfo") or {}).get("journal") or {}).get("title")
        published = item.get("firstPublicationDate") or (
            str(item["pubYear"]) if item.get("pubYear") else None
        )
        try:
            papers.append(
                Paper(
                    id=f"{source}:{ext_id}",
                    title=title.rstrip("."),
                    source="europepmc",
                    authors=parse_authors(item),
                    abstract=clean_text(item.get("abstractText")),
                    published=published,
                    url=f"https://europepmc.org/article/{source}/{ext_id}",
                    doi=(item.get("doi") or "").strip() or None,
                    pdf_url=pick_pdf_url(item),
                    publisher=journal,
                    citation_count=item.get("citedByCount"),
                    is_open_access=True if flag == "Y" else False if flag == "N" else None,
                )
            )
        except ValidationError as exc:
            logger.warning("Skipping invalid Europe PMC record %s: %s", ext_id, exc)
    return papers


async def search_europepmc(query: str, max_results: int = 5) -> list[Paper]:
    """Search Europe PMC (includes PubMed, PMC and preprints)."""
    query = query.strip()
    if not query:
        return []
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20.")

    params = {
        "query": query,
        "format": "json",
        "resultType": "core",
        "pageSize": max_results,
    }
    headers = {"User-Agent": f"ARIA-FYP/0.2 (mailto:{CONTACT_EMAIL})"}

    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        response = await client.get(EUROPEPMC_URL, params=params, headers=headers)
        response.raise_for_status()

    return parse_papers((response.json().get("resultList") or {}).get("result") or [])
