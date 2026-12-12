import asyncio
import logging
from urllib.parse import quote

import httpx
from pydantic import ValidationError

from app.config import CONTACT_EMAIL
from app.schemas import Paper

logger = logging.getLogger(__name__)

UNPAYWALL_URL = "https://api.unpaywall.org/v2/"
_cache: dict[str, str | None] = {}


async def find_pdf_url(client: httpx.AsyncClient, doi: str) -> str | None:
    """Ask Unpaywall for a legal free PDF link for one DOI."""
    doi = doi.strip().lower()
    if doi in _cache:
        return _cache[doi]

    url = None
    try:
        response = await client.get(
            UNPAYWALL_URL + quote(doi, safe="/"),
            params={"email": CONTACT_EMAIL},
        )
        if response.status_code == 200:
            data = response.json()
            locations = [data.get("best_oa_location")] + (data.get("oa_locations") or [])
            for location in locations:
                if location and location.get("url_for_pdf"):
                    url = location["url_for_pdf"]
                    break
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Unpaywall failed for %s: %r", doi, exc)
        return None  # do not cache failures

    _cache[doi] = url
    return url


async def add_missing_pdfs(papers: list[Paper]) -> list[Paper]:
    """Fill in pdf_url for papers that have a DOI but no PDF link."""
    if not CONTACT_EMAIL:
        return papers  # Unpaywall requires an email

    todo = [i for i, p in enumerate(papers) if p.doi and not p.pdf_url]
    if not todo:
        return papers

    semaphore = asyncio.Semaphore(5)
    headers = {"User-Agent": f"ARIA-FYP/0.2 (mailto:{CONTACT_EMAIL})"}

    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True, headers=headers) as client:

        async def lookup(i: int):
            async with semaphore:
                return i, await find_pdf_url(client, papers[i].doi)

        found = await asyncio.gather(*(lookup(i) for i in todo))

    out = list(papers)
    for i, url in found:
        if not url:
            continue
        try:
            out[i] = Paper.model_validate(
                {**papers[i].model_dump(), "pdf_url": url, "is_open_access": True}
            )
        except ValidationError:
            continue
    return out
