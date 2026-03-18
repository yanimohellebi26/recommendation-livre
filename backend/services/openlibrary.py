import asyncio
import logging

import httpx
from urllib.parse import quote

logger = logging.getLogger(__name__)

OPEN_LIBRARY_BASE = "https://openlibrary.org"
_MAX_RETRIES = 2
_RETRY_DELAY = 1.0


async def _get_with_retry(
    client: httpx.AsyncClient,
    url: str,
    *,
    params: dict | None = None,
    max_retries: int = _MAX_RETRIES,
) -> httpx.Response | None:
    """GET with retries on timeouts and 5xx errors."""
    for attempt in range(max_retries + 1):
        try:
            response = await client.get(url, params=params)
            if response.status_code >= 500 and attempt < max_retries:
                logger.warning("Open Library returned %d for %s (attempt %d)", response.status_code, url, attempt + 1)
                await asyncio.sleep(_RETRY_DELAY)
                continue
            return response
        except httpx.TimeoutException:
            if attempt < max_retries:
                logger.warning("Timeout fetching %s (attempt %d)", url, attempt + 1)
                await asyncio.sleep(_RETRY_DELAY)
                continue
            logger.warning("Timeout fetching %s after %d attempts", url, max_retries + 1)
            return None
    return None


async def get_book_info(title: str) -> dict | None:
    """Search Open Library by title and return book metadata."""
    logger.info("Searching Open Library for: %s", title)

    search_url = f"{OPEN_LIBRARY_BASE}/search.json"

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await _get_with_retry(client, search_url, params={"title": title})
            if response is None or response.status_code != 200:
                logger.warning("Open Library search failed for: %s (status=%s)", title, getattr(response, "status_code", "timeout"))
                return None

            data = response.json()
            docs = data.get("docs", [])
            if not docs:
                logger.info("No results found for: %s", title)
                return None

            first = docs[0]
            work_key = first.get("key")
            real_title = first.get("title", "Unknown title")
            author_names = first.get("author_name") or ["Unknown author"]
            author = author_names[0]
            year = first.get("first_publish_year", "Unknown year")
            cover_id = first.get("cover_i")
            cover_url = f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None

            description = None
            if work_key:
                detail_url = f"{OPEN_LIBRARY_BASE}{work_key}.json"
                detail_response = await _get_with_retry(client, detail_url)

                if detail_response and detail_response.status_code == 200:
                    detail_data = detail_response.json()
                    desc = detail_data.get("description")
                    if isinstance(desc, dict):
                        description = desc.get("value", "").strip()
                    elif isinstance(desc, str):
                        description = desc.strip()

            logger.info("Found: %s (%s, %s)", real_title, author, year)
            return {
                "title": real_title,
                "author": author,
                "year": year,
                "description": description or "No description available.",
                "cover_url": cover_url,
            }

        except Exception:
            logger.exception("Unexpected error searching Open Library for: %s", title)
            return None
