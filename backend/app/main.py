import logging

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.schemas import SearchResponse
from app.tools.paper_search import search_papers as search_all_sources

logger = logging.getLogger(__name__)

app = FastAPI(
    title="ARIA smart research assistant",
    description="ARIA helps researchers find relevant papers from arXiv, Crossref, and OpenAlex.",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to ARIA",
        "project": "smart research assistant",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "ARIA backend"}


@app.get("/papers/search/all", response_model=SearchResponse)
async def search_all_papers(
    query: str = Query(..., min_length=2, max_length=200),
    per_source: int = Query(default=5, ge=1, le=20),
) -> SearchResponse:
    """Search arXiv, Crossref, and OpenAlex together."""
    try:
        result = await search_all_sources(query=query, per_source=per_source)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503, detail="All paper sources failed."
        ) from exc
    return SearchResponse(papers=result.papers, failed_sources=result.failed_sources)
