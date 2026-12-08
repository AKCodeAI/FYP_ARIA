import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)

RETRY_STATUS = {429, 500, 502, 503, 504}
ATTEMPTS = 3

_client: httpx.AsyncClient | None = None


def get_client() -> httpx.AsyncClient:
    """Return a shared, pooled HTTP client (created lazily)."""
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(
            timeout=20.0,
            follow_redirects=True,
            limits=httpx.Limits(max_connections=20, max_keepalive_connections=10),
        )
    return _client


async def close_client() -> None:
    """Close the shared client during application shutdown."""
    global _client
    if _client is not None and not _client.is_closed:
        await _client.aclose()
    _client = None


async def request(method: str, url: str, *, attempts: int = ATTEMPTS, **kwargs) -> httpx.Response:
    """Perform an HTTP request with retries and exponential backoff.

    Transport errors and retryable status codes are retried; other HTTP
    status codes are raised immediately via ``raise_for_status``.
    """
    client = get_client()

    for attempt in range(1, attempts + 1):
        try:
            response = await client.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            if attempt == attempts:
                raise
            logger.warning("Transport error on %s (attempt %d): %r", url, attempt, exc)
            await asyncio.sleep(2 ** (attempt - 1))
            continue

        if response.status_code in RETRY_STATUS and attempt < attempts:
            logger.warning(
                "Retryable status %d on %s (attempt %d)",
                response.status_code,
                url,
                attempt,
            )
            await asyncio.sleep(2 ** (attempt - 1))
            continue

        response.raise_for_status()
        return response

    raise RuntimeError("unreachable")
