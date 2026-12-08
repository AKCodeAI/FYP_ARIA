"""HTTP helpers for the Streamlit frontend."""

import os

import httpx

BACKEND_URL = os.getenv("ARIA_BACKEND_URL", "http://127.0.0.1:8000")
TIMEOUT = 60.0


class ApiError(RuntimeError):
    """Raised when the ARIA backend cannot fulfil a request."""


def _url(path: str) -> str:
    return f"{BACKEND_URL.rstrip('/')}{path}"


def search_papers(query: str, per_source: int = 5) -> dict:
    """Search all backend sources and return the decoded JSON response."""
    try:
        response = httpx.get(
            _url("/papers/search/all"),
            params={"query": query, "per_source": per_source},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ApiError(f"Search failed: {exc}") from exc
    return response.json()


def summarize_paper(paper: dict, max_words: int = 120) -> str:
    """Ask the backend to summarize a single paper."""
    try:
        response = httpx.post(
            _url("/papers/summarize"),
            params={"max_words": max_words},
            json=paper,
            timeout=TIMEOUT,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ApiError(f"Summarization failed: {exc}") from exc
    return response.json()["summary"]
