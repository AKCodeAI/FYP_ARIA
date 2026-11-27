import os
import httpx
from app.schemas import Paper

SEARCH_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
FIELDS = (
    "title,authors,abstract,publicationDate,year,externalIds,"
    "url,openAccessPdf,citationCount,isOpenAccess"
)
class SemanticScholarRateLimitError(Exception):
    """Exception raised when the Semantic Scholar API rate limit is exceeded."""
    def __init__(self, retry_after: str | None=None):
        super().__init__("Semantic Scholar API rate limit exceeded.")
        self.retry_after = retry_after

async def search_semantic_scholar(
    query:str,
    max_result: int =5,
    *,
    transport:httpx.AsyncBaseTransport | None = None,
) -> list[Paper]:
    """ Search Semantic Scholar and convert result into Paper objects. """
    query = query.strip()
    if not query:
        return []
    if not 1 <= max_result<=100:
        raise ValueError("max_results must be between 1 and 100.")
    headers= {"Accept": "application/json"}
    api_key = os.getenv("SEMANTIC_SCHOLAR_API_KEY")
    if api_key:
        headers["x-api-key"] = api_key
    params = {"query": query, "limit": max_result, "fields": FIELDS}
    async with httpx.AsyncClient(timeout=20.0, transport=transport) as clients:
        response = await clients.get(SEARCH_URL, headers=headers, params=params)
    if response.status_code == 429:
        raise SemanticScholarRateLimitError(response.headers.get("Retry-After"))
    response.raise_for_status()
    papers= []
    for record in response.json()["data"]:
        paper_id=record.get("paperId")
        title= (record.get("title") or "").strip()
        if not paper_id or not title :
            continue

        authors = {
            author["name"].strip()
            for author in record.get('authors') or []
            if (author.get("name") or "").strip()
        }
        year = record.get("year")
        papers.append(
                    Paper(
                id=paper_id,
                title=title,
                authors=authors,
                abstract=record.get("abstract"),
                published=record.get("publicationDate") or (str(year) if year else None),
                doi=(record.get("externalIds") or {}).get("DOI"),
                url=record.get("url"),
                pdf_url=(record.get("openAccessPdf") or {}).get("url") or None,
                citation_count=record.get("citationCount"),
                is_open_access=record.get("isOpenAccess"),
                source="semantic_scholar",
            )
        )
    return papers
