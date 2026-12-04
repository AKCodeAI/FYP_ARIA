import asyncio
import logging
import time
from dataclasses import dataclass, field

from app.schemas import Paper
from app.services.dedupe import dedupe_and_merge
from app.tools.arxiv import search_arxiv
from app.tools.crossref import search_crossref
from app.tools.openalex import search_openalex


logger = logging.getLogger(__name__)

SOURCE_TIMEOUT = 15
CACHE_TTL = 3600

SOURCES = (
    ("arxiv", search_arxiv),
    ("crossref", search_crossref),
    ("openalex", search_openalex),
)

_cache: dict[tuple[str, int], tuple[float, "SearchResult"]] = {}


@dataclass
class SearchResult:
    papers: list[Paper]
    failed_sources: list[str] = field(default_factory=list)


async def search_papers(query: str, per_source: int = 5) -> SearchResult:
    """Search the three sources concurrently and combine successful results."""

    query = query.strip()

    if not query:
        return SearchResult(papers=[])

    if not 1 <= per_source <= 20:
        raise ValueError("per_source must be between 1 and 20.")

    key = (query.lower(), per_source)

    hit = _cache.get(key)

    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]

    results = await asyncio.gather(
        *(
            asyncio.wait_for(fn(query, per_source), SOURCE_TIMEOUT)
            for _, fn in SOURCES
        ),
        return_exceptions=True,
    )

    papers: list[Paper] = []
    failed: list[str] = []

    for (name, _), result in zip(SOURCES, results, strict=True):

        if isinstance(result, asyncio.CancelledError):
            raise result

        if isinstance(result, BaseException):
            logger.warning("Search failed for %s: %r", name, result)
            failed.append(name)
            continue

        papers.extend(result)

    if len(failed) == len(SOURCES):
        raise RuntimeError(
            "All paper sources failed. Check the source warnings."
        )

    output = SearchResult(
        papers=dedupe_and_merge(papers),
        failed_sources=failed,
    )

    if not failed:
        _cache[key] = (time.time(), output)

    return output
