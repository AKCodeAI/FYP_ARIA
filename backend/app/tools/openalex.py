import httpx

from app.schemas import Paper


OPENALEX_URL = "https://api.openalex.org/works"


def restore_abstract(index: dict[str, list[int]] | None) -> str | None:
    """Rebuild abstract text from OpenAlex word positions."""
    if not index:
        return None

    words = [
        (position, word)
        for word, positions in index.items()
        for position in positions
    ]
    return " ".join(word for _, word in sorted(words)) or None


def parse_papers(works: list[dict]) -> list[Paper]:
    """Convert OpenAlex works into ARIA Paper objects."""
    papers = []

    for work in works:
        work_id = work.get("id")
        title = (work.get("display_name") or "").strip()
        if not work_id or not title:
            continue

        authors = []
        for authorship in work.get("authorships") or []:
            author = authorship.get("author") or {}
            name = (author.get("display_name") or "").strip()
            if name:
                authors.append(name)

        doi_url = work.get("doi")
        primary = work.get("primary_location") or {}
        open_location = work.get("best_oa_location") or {}
        access = work.get("open_access") or {}

        papers.append(
            Paper(
                id=work_id,
                title=title,
                authors=authors,
                abstract=restore_abstract(work.get("abstract_inverted_index")),
                published=work.get("publication_date"),
                doi=doi_url.removeprefix("https://doi.org/") if doi_url else None,
                url=primary.get("landing_page_url") or doi_url or work_id,
                pdf_url=open_location.get("pdf_url"),
                source="openalex",
                citation_count=work.get("cited_by_count"),
                is_open_access=access.get("is_oa"),
            )
        )

    return papers


async def search_openalex(query: str, max_results: int = 5) -> list[Paper]:
    """Search OpenAlex by topic and return validated papers."""
    query = query.strip()
    if not query:
        return []
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20.")

    params = {
        "search": query,
        "per_page": max_results,
        "select": (
            "id,display_name,doi,authorships,abstract_inverted_index,"
            "publication_date,primary_location,best_oa_location,"
            "open_access,cited_by_count"
        ),
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(OPENALEX_URL, params=params)
        response.raise_for_status()

    return parse_papers(response.json()["results"])
