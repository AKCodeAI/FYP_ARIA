import asyncio
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass, field

from app.config import CACHE_MAX, CACHE_TTL, MAX_PER_SOURCE, SOURCE_TIMEOUT
from app.schemas import Paper
from app.services.dedupe import dedupe_and_merge
from app.tools.arxiv import search_arxiv
from app.tools.crossref import search_crossref
from app.tools.openalex import search_openalex
from app.tools.europepmc import search_europepmc
from app.tools.pubmed import search_pubmed
from app.tools.openaire import search_openaire


logger = logging.getLogger(__name__)

SOURCES = (
    ("arxiv", search_arxiv),
    ("crossref", search_crossref),
    ("openalex", search_openalex),
    ("europepmc", search_europepmc),
    ("pubmed", search_pubmed),
    ("openaire", search_openaire),
)


@dataclass
class SearchResult:
    papers: list[Paper]
    failed_sources: list[str] = field(default_factory=list)


# Bounded, TTL-based cache keyed by (query, per_source).
_cache: "OrderedDict[tuple[str, int], tuple[float, SearchResult]]" = OrderedDict()


def _cache_get(key: tuple[str, int]) -> SearchResult | None:
    hit = _cache.get(key)
    if hit is None:
        return None
    if time.time() - hit[0] >= CACHE_TTL:
        _cache.pop(key, None)
        return None
    _cache.move_to_end(key)
    return hit[1]


def _cache_put(key: tuple[str, int], value: SearchResult) -> None:
    _cache[key] = (time.time(), value)
    _cache.move_to_end(key)
    while len(_cache) > CACHE_MAX:
        _cache.popitem(last=False)


async def search_papers(query: str, per_source: int = 5) -> SearchResult:
    """Search the three sources concurrently and combine successful results."""

    query = query.strip()

    if not query:
        return SearchResult(papers=[])

    if not 1 <= per_source <= MAX_PER_SOURCE:
        raise ValueError(f"per_source must be between 1 and {MAX_PER_SOURCE}.")

    key = (query.lower(), per_source)

    cached = _cache_get(key)
    if cached is not None:
        return cached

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
        _cache_put(key, output)

    return output
