import asyncio
import logging
import re
import unicodedata

import httpx

logger = logging.getLogger(__name__)

OPEN_LIBRARY_BASE = "https://openlibrary.org"
_MAX_RETRIES = 2
_RETRY_DELAY = 1.0
_SEARCH_LIMIT = 10
_SEARCH_FIELDS = "key,title,author_name,first_publish_year,cover_i,edition_count"
_NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}


def _normalize(text: object) -> str:
    """Lowercase ASCII words only, so "Saint-Exupéry" and "saint exupery" compare equal."""
    ascii_text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).strip()


def _surname(author: str) -> str | None:
    words = [word for word in _normalize(author).split() if word not in _NAME_SUFFIXES]
    return words[-1] if words else None


def _clean_author(name: str) -> str:
    """Drop role notes Open Library sometimes keeps in names, e.g. "Paulo Coelho (Author)"."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", name).strip() or name


def _pick_doc(docs: list[dict], title: str, surname: str | None = None) -> dict | None:
    """Pick the search result that is the requested book, not a namesake or a spin-off.

    With ``surname``, results by other authors are dropped. Among exact title matches,
    the one with a cover and the most editions wins (usually the canonical work);
    otherwise Open Library's own ranking decides.
    """
    if surname:
        docs = [
            doc for doc in docs
            if any(surname in _normalize(name).split() for name in doc.get("author_name") or [])
        ]
    exact = [doc for doc in docs if _normalize(doc.get("title")) == _normalize(title)]
    if exact:
        return max(exact, key=lambda doc: (bool(doc.get("cover_i")), doc.get("edition_count") or 0))
    return docs[0] if docs else None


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


async def get_book_info(title: str, author: str | None = None) -> dict | None:
    """Search Open Library for a book and return its metadata.

    A title alone is ambiguous ("The Alchemist" ranks Ben Jonson's 1612 play first), so
    the author suggested by the LLM is part of the search when it is known. If that finds
    nothing (Open Library may spell the name differently), the title is searched alone
    and only books by the same surname are kept: no match is better than another book.
    """
    author = (author or "").strip()
    if author.lower() in ("unknown", "unknown author"):
        author = ""
    logger.info("Searching Open Library for: %s (%s)", title, author or "author unknown")

    search_url = f"{OPEN_LIBRARY_BASE}/search.json"
    # (query, surname filter): title and author first, then the title alone filtered by surname.
    searches = [({"title": title}, None)]
    if author:
        searches = [({"title": title, "author": author}, None), ({"title": title}, _surname(author))]

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            first = None
            for params, surname in searches:
                response = await _get_with_retry(
                    client,
                    search_url,
                    params={**params, "limit": _SEARCH_LIMIT, "fields": _SEARCH_FIELDS},
                )
                if response is None or response.status_code != 200:
                    logger.warning("Open Library search failed for: %s (status=%s)", title, getattr(response, "status_code", "timeout"))
                    return None
                first = _pick_doc(response.json().get("docs", []), title, surname)
                if first:
                    break

            if not first:
                logger.info("No results found for: %s", title)
                return None

            work_key = first.get("key")
            real_title = first.get("title", "Unknown title")
            author_names = first.get("author_name") or ["Unknown author"]
            author = _clean_author(author_names[0])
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
