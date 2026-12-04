import logging
import re
import xml.etree.ElementTree as ET

import httpx
from pydantic import ValidationError

from app.config import CONTACT_EMAIL
from app.schemas import Paper

logger = logging.getLogger(__name__)

ARXIV_URL = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
ARXIV_NS = "{http://arxiv.org/schemas/atom}"


def clean_text(value: str | None) -> str:
    """Remove extra spaces and line breaks from text."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def build_query(query: str) -> str:
    """Turn 'AI in healthcare' into 'all:AI AND all:in AND all:healthcare'."""
    words = re.findall(r"[\w-]+", query)
    return " AND ".join(f"all:{word}" for word in words)


def parse_papers(xml_content: str) -> list[Paper]:
    """Convert arXiv Atom entries into validated Paper objects."""
    root = ET.fromstring(xml_content)
    papers: list[Paper] = []

    for entry in root.findall(f"{ATOM}entry"):
        title = clean_text(entry.findtext(f"{ATOM}title"))
        url = clean_text(entry.findtext(f"{ATOM}id"))

        if not title or not url or "api/errors" in url:
            continue

        # Works for new IDs (2203.03616v1) and old ones (hep-th/9901001v1).
        arxiv_id = url.split("/abs/")[-1]

        authors = [
            clean_text(author.findtext(f"{ATOM}name"))
            for author in entry.findall(f"{ATOM}author")
        ]
        doi = clean_text(entry.findtext(f"{ARXIV_NS}doi")) or None

        try:
            papers.append(
                Paper(
                    id=arxiv_id,
                    title=title,
                    authors=[name for name in authors if name],
                    abstract=clean_text(entry.findtext(f"{ATOM}summary")) or None,
                    published=clean_text(entry.findtext(f"{ATOM}published")) or None,
                    url=url.replace("http://", "https://", 1),
                    doi=doi,
                    pdf_url=f"https://arxiv.org/pdf/{arxiv_id}",
                    is_open_access=True,
                    source="arxiv",
                )
            )
        except ValidationError as exc:
            logger.warning("Skipping invalid arXiv record %s: %s", arxiv_id, exc)

    return papers


async def search_arxiv(query: str, max_results: int = 5) -> list[Paper]:
    """Search arXiv and return papers using the common schema."""
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20.")

    search_query = build_query(query)
    if not search_query:
        return []

    params = {
        "search_query": search_query,
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    headers = {
        "User-Agent": f"ARIA-FYP/0.2 (mailto:{CONTACT_EMAIL})",
        "Accept": "application/atom+xml",
    }

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        response = await client.get(ARXIV_URL, params=params, headers=headers)
        response.raise_for_status()

    return parse_papers(response.text)
