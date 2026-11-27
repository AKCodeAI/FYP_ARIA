import logging
import xml.etree.ElementTree as ET
import httpx
from fastapi import FastAPI, Query,HTTPException
from pydantic import ValidationError
from app.schemas import Paper
from app.tools.arxiv import search_arxiv
from app.tools.paper_search import search_papers as search_all_sources
logger = logging.getLogger(__name__) # that is getlogger object is used to log messages for a specific module or class. It allows you to control the logging level and format for that specific module or class, rather than using the root logger which applies to the entire application.

app =FastAPI(
    title="ARIA smart research assistant",
    description="ARIA is a smart research assistant that helps researchers to find relevant papers from arXiv and other sources. It uses advanced search algorithms to provide accurate and relevant results.",
    version="0.2.0"
)


@app.get("/")
def home():
    return {
        "message":"Welcome to ARIA",
        "project":"smart research assistant",
        "status":"running"
    }


@app.get("/health")
def health_check():
    return {
        "status":"healthy",
        "service":"ARIA backend"
    }


@app.get("/papers/search/all", response_model=list[Paper])
async def search_all_papers(
    query: str = Query(..., min_length=2, max_length=200),
    per_source: int = Query(default=1, ge=1, le=20),
) -> list[Paper]:
    """Search arXiv, Crossref, and OpenAlex together."""
    try:
        return await search_all_sources(query=query, per_source=per_source)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail="All three paper sources failed.",
        ) from exc