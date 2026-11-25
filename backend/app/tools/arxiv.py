import re
import xml.etree.ElementTree as ET

import httpx

from app.schemas import Paper


ARXIV_URL = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"


def clean_text(value: str | None) -> str:
    """Remove extra spaces and line breaks from text."""
    if value is None:
        return ""

    return re.sub(r"\s+", " ", value).strip()


def parse_papers(xml_content: str) -> list[Paper]:
    """Convert arXiv Atom entries into validated Paper objects."""
    root = ET.fromstring(xml_content)
    papers: list[Paper] = []

    for entry in root.findall(f"{ATOM}entry"):
        title = clean_text(entry.findtext(f"{ATOM}title"))
        url = clean_text(entry.findtext(f"{ATOM}id"))

        if not title or not url or "api/errors" in url:
            continue

        authors = [
            clean_text(author.findtext(f"{ATOM}name"))
            for author in entry.findall(f"{ATOM}author")
        ]

        paper = Paper(
            id=url.rstrip("/").split("/")[-1],
            title=title,
            authors=[name for name in authors if name],
            abstract=clean_text(entry.findtext(f"{ATOM}summary")) or None,
            published=clean_text(entry.findtext(f"{ATOM}published")) or None,
            url=url,
            source="arxiv",
        )
        papers.append(paper)

    return papers


async def search_arxiv(query: str, max_results: int = 5) -> list[Paper]:
    """Search arXiv and return papers using the common schema."""
    safe_query = clean_text(query.replace('"', " "))
    if not safe_query:
        return []

    params = {
        "search_query": f'all:"{safe_query}"',
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    headers = {
        "User-Agent": "ARIA-FYP/0.1 (academic research project)",
        "Accept": "application/atom+xml",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(ARXIV_URL, params=params, headers=headers)
        response.raise_for_status()

    return parse_papers(response.text)