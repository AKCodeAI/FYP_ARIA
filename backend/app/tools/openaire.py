import html
import logging
import re

import httpx
from pydantic import ValidationError

from app.config import CONTACT_EMAIL
from app.schemas import Paper

logger = logging.getLogger(__name__)

OPENAIRE_URL = "https://api.openaire.eu/graph/v3/research-products"


def clean_text(raw) -> str | None:
    if not isinstance(raw, str) or not raw:
        return None
    text = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def find_doi(product: dict) -> str | None:
    pids = list(product.get("pids") or [])
    for instance in product.get("instances") or []:
        pids += instance.get("pids") or []
    for pid in pids:
        if (pid.get("scheme") or "").lower() == "doi" and pid.get("value"):
            return pid["value"].strip()
    return None


def find_pdf_url(product: dict) -> str | None:
    for instance in product.get("instances") or []:
        for url in instance.get("urls") or []:
            if isinstance(url, str) and url.lower().split("?")[0].endswith(".pdf"):
                return url
    return None


def parse_papers(results: list[dict]) -> list[Paper]:
    papers = []
    for product in results:
        product_id = product.get("id")
        title = clean_text(product.get("mainTitle") or product.get("title"))
        if not product_id or not title:
            continue

        authors = []
        for a in product.get("authors") or []:
            name = a.get("fullName") or " ".join(
                p for p in (a.get("name"), a.get("surname")) if p
            )
            if name and name.strip():
                authors.append(name.strip())

        descriptions = product.get("descriptions") or []
        if isinstance(descriptions, str):
            descriptions = [descriptions]
        abstract = clean_text(max((d for d in descriptions if isinstance(d, str)), key=len, default=None))

        doi = find_doi(product)
        label = ((product.get("bestAccessRight") or {}).get("label") or "").lower()
        is_oa = True if label == "open access" else False if label in ("closed access", "restricted") else None

        count = ((product.get("indicators") or {}).get("citationImpact") or {}).get("citationCount")
        try:
            count = int(count) if count is not None else None
        except (TypeError, ValueError):
            count = None

        first_url = next(
            (u for i in product.get("instances") or [] for u in i.get("urls") or [] if isinstance(u, str)),
            None,
        )
        try:
            papers.append(
                Paper(
                    id=product_id,
                    title=title,
                    source="openaire",
                    authors=authors,
                    abstract=abstract,
                    published=product.get("publicationDate"),
                    url=f"https://doi.org/{doi}" if doi else first_url,
                    doi=doi,
                    pdf_url=find_pdf_url(product),
                    publisher=product.get("publisher") if isinstance(product.get("publisher"), str) else None,
                    citation_count=count,
                    is_open_access=is_oa,
                )
            )
        except ValidationError as exc:
            logger.warning("Skipping invalid OpenAIRE record %s: %s", product_id, exc)
    return papers


async def search_openaire(query: str, max_results: int = 5) -> list[Paper]:
    """Search OpenAIRE Graph for publications."""
    query = query.strip()
    if not query:
        return []
    if not 1 <= max_results <= 20:
        raise ValueError("max_results must be between 1 and 20.")

    params = {"search": query, "type": "publication", "pageSize": min(100, max_results * 5)}
    headers = {"User-Agent": f"ARIA-FYP/0.2 (mailto:{CONTACT_EMAIL})"}

    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        response = await client.get(OPENAIRE_URL, params=params, headers=headers)
        response.raise_for_status()

    papers = parse_papers(response.json().get("results") or [])
    papers.sort(key=lambda paper: not paper.abstract)  # stable: records with abstracts first
    return papers[:max_results]
