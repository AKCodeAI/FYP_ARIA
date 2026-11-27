import asyncio
import logging

from app.schemas import Paper
from app.tools.arxiv import search_arxiv
from app.tools.crossref import search_crossref
from app.tools.openalex import search_openalex


logger = logging.getLogger(__name__)


async def search_papers(query: str, per_source: int = 5) -> list[Paper]:
    """Search the three sources concurrently and combine successful results."""
    query = query.strip()
    if not query:
        return []
    if not 1 <= per_source <= 20:
        raise ValueError("per_source must be between 1 and 20.")

    sources = (
        ("arxiv", search_arxiv),
        ("crossref", search_crossref),
        ("openalex", search_openalex),
    )
    results = await asyncio.gather(
        *(search(query, per_source) for _, search in sources),
        return_exceptions=True,
    )

    papers: list[Paper] = []
    failures: list[str] = []

    for (source, _), result in zip(sources, results, strict=True):
        if isinstance(result, asyncio.CancelledError):
            raise result
        if isinstance(result, Exception):
            logger.warning("Search failed for %s: %s", source, result)
            failures.append(source)
            continue
        papers.extend(result)

    if len(failures) == len(sources):
        raise RuntimeError("All paper sources failed. Check the source warnings.")

    return papers
