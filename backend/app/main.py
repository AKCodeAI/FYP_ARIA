import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.config import ALLOWED_ORIGINS, OPENAI_API_KEY, OPENAI_MODEL
from app.schemas import Paper, SearchResponse, SummaryResponse
from app.services.http import close_client, request
from app.tools.paper_search import search_papers as search_all_sources

logger = logging.getLogger(__name__)

OPENAI_CHAT_URL = "https://api.openai.com/v1/chat/completions"


@asynccontextmanager
async def lifespan(_: FastAPI):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    yield
    await close_client()


app = FastAPI(
    title="ARIA smart research assistant",
    description="ARIA helps researchers find and summarize relevant papers from arXiv, Crossref, and OpenAlex.",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def home():
    return {
        "message": "Welcome to ARIA",
        "project": "smart research assistant",
        "status": "running",
        "version": __version__,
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


@app.post("/papers/summarize", response_model=SummaryResponse)
async def summarize_paper(
    paper: Paper,
    max_words: int = Query(default=120, ge=30, le=500),
) -> SummaryResponse:
    """Summarize a paper's abstract (or title) with the OpenAI API."""
    if not OPENAI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail="OPENAI_API_KEY is not configured.",
        )

    text = paper.abstract or paper.title
    prompt = (
        f"Summarize the following research paper in at most {max_words} words.\n\n"
        f"Title: {paper.title}\n\n{text}"
    )
    payload = {
        "model": OPENAI_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are a concise scientific research assistant.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.2,
    }

    try:
        response = await request(
            "POST",
            OPENAI_CHAT_URL,
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json=payload,
        )
    except httpx.HTTPError as exc:
        logger.warning("Summarization request failed: %r", exc)
        raise HTTPException(
            status_code=502, detail="Summarization service failed."
        ) from exc

    try:
        summary = response.json()["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError) as exc:
        raise HTTPException(
            status_code=502, detail="Unexpected summarization response."
        ) from exc

    if not summary:
        raise HTTPException(status_code=502, detail="Empty summarization response.")

    return SummaryResponse(summary=summary)
