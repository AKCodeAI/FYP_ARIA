import httpx

from app.schemas import Paper


CROSSREF_URL = "https://api.crossref.org/works"


def parse_papers(items: list[dict]) -> list[Paper]:
    """Convert Crossref journal articles into ARIA Paper objects."""
    papers = []

    for item in items:
        doi = (item.get("DOI") or "").strip()
        titles = item.get("title") or []
        title = titles[0].strip() if titles else ""
        if not doi or not title:
            continue

        authors = []
        for author in item.get("author") or []:
            name = author.get("name") or " ".join(
                part for part in (author.get("given"), author.get("family")) if part
            )
            if name.strip():
                authors.append(name.strip())

        # Keep the precision Crossref supplies: YYYY, YYYY-MM, or YYYY-MM-DD.
        date_parts = (item.get("published") or {}).get("date-parts") or []
        published = None
        if date_parts and date_parts[0]:
            published = "-".join(f"{part:02d}" for part in date_parts[0])

        papers.append(
            Paper(
                id=doi,
                doi=doi,
                title=title,
                authors=authors,
                abstract=item.get("abstract") or None,
                published=published,
                url=item.get("URL") or f"https://doi.org/{doi}",
                source="crossref",
                publisher=item.get("publisher") or None,
                citation_count=item.get("is-referenced-by-count"),
            )
        )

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
        "filter": "type:journal-article",
        "rows": max_results,
    }
    headers = {"User-Agent": "ARIA-FYP/0.2 (academic research project)"}

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(CROSSREF_URL, params=params, headers=headers)
        response.raise_for_status()

    return parse_papers(response.json()["message"]["items"])
