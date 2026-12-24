import asyncio
import logging
import re

import httpx

from services.titles import normalize as _normalize
from services.titles import same_work

logger = logging.getLogger(__name__)

OPEN_LIBRARY_BASE = "https://openlibrary.org"
_MAX_RETRIES = 2
_RETRY_DELAY = 1.0
_SEARCH_LIMIT = 10
_SEARCH_FIELDS = "key,title,author_name,first_publish_year,publish_year,cover_i,edition_count"
_SOURCE_FIELDS = "title,author_name,first_publish_year,readinglog_count,subject"
# A title identifies a book when one author has this many readers, and this many times the next one's.
_MIN_READERS = 100
_DOMINANCE = 5
_NAME_SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}

_MAX_SUBJECTS = 8
# Open Library subjects mix themes with shelf marks, reading levels, awards and formats.
_GENERIC_SUBJECTS = {
    "fiction", "roman", "romans", "novela", "novel", "novels", "literature", "literary", "classics", "drama",
    "classic literature", "contemporary fiction", "general", "ficcion", "translations", "adaptations",
}
_NOISY_SUBJECT = re.compile(
    r"new york times|bestseller|reviewed|large type|large print|reading level|translat|traduc|accessible|"
    r"in library|open_|open library|staff pick|long now|donor|textbook|readers|comic books|manuscript|"
    r"correspondence|facsimile|works by|single author|amerikanisch|general|criticism|literature|award|"
    r"authors|english|american",
    re.IGNORECASE,
)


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


def _publication_year(doc: dict, model_year: object = None) -> int | str:
    """The year the book first came out, from Open Library and the model.

    Open Library's ``first_publish_year`` is the earliest date typed on any edition, so one
    misdated edition is enough to move it back (*Addie LaRue*, 2020, was dated 2015), and a
    translation filed on its own only has its own date (*The Memory Police*, 1994, was 2020).
    The model's year settles both cases: a later one counts if an edition carries it, an
    earlier one because no edition can precede the first.
    """
    first = doc.get("first_publish_year")
    try:
        claimed = int(str(model_year))
    except ValueError:
        return first or "Unknown year"
    if not first or claimed < first or claimed in (doc.get("publish_year") or []):
        return claimed
    return first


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


def useful_subjects(subjects: list[str], title: str = "", author: str = "") -> list[str]:
    """Keep the subjects that say what the book is about, in Open Library's order."""
    seen = {_normalize(title), _normalize(author)}
    kept = []
    for subject in subjects:
        name = _normalize(subject)
        if (
            not name
            or name in seen
            or name in _GENERIC_SUBJECTS
            or len(subject) > 40
            or not subject.isascii()
            or re.search(r"[:=\d]|--", subject)
            or _NOISY_SUBJECT.search(subject)
        ):
            continue
        seen.add(name)
        kept.append(subject)
        if len(kept) == _MAX_SUBJECTS:
            break
    return kept


async def get_source_record(title: str) -> dict | None:
    """Describe the book the reader named: title, author, year and themes.

    Records with that title are grouped by author and ranked by readers. The first group is
    used only if it clearly dominates: "Norwegian Wood" is Murakami's novel, not the book on
    firewood, but "The Stranger" could be several novels (Camus's is filed under its French
    title). ``None`` when in doubt, when nothing matches or on failure: the model then works
    from the reader's words, which beats describing the wrong book to it.
    """
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(
                f"{OPEN_LIBRARY_BASE}/search.json",
                params={"title": title, "limit": 2 * _SEARCH_LIMIT, "fields": _SOURCE_FIELDS},
            )
            response.raise_for_status()
            docs = response.json().get("docs", [])
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Open Library source lookup failed for %s: %s", title, exc)
        return None

    by_author: dict[str, list[dict]] = {}
    for doc in docs:
        if doc.get("title") and doc.get("author_name") and same_work(title, doc["title"]):
            by_author.setdefault(_clean_author(doc["author_name"][0]), []).append(doc)

    def readers(group: list[dict]) -> int:
        return sum(doc.get("readinglog_count") or 0 for doc in group)

    ranked = sorted(by_author.items(), key=lambda item: readers(item[1]), reverse=True)
    if not ranked or readers(ranked[0][1]) < _MIN_READERS:
        return None
    if len(ranked) > 1 and readers(ranked[0][1]) < _DOMINANCE * readers(ranked[1][1]):
        logger.info("Ambiguous title on Open Library, no source record: %s", title)
        return None

    author, group = ranked[0]
    group.sort(key=lambda doc: doc.get("readinglog_count") or 0, reverse=True)
    years = [doc["first_publish_year"] for doc in group if doc.get("first_publish_year")]
    subjects = [subject for doc in group for subject in doc.get("subject") or []]
    return {
        "title": group[0]["title"].strip(),
        "author": author,
        "year": min(years, default=None),
        "subjects": useful_subjects(subjects, group[0]["title"], author),
    }


async def get_book_info(title: str, author: str | None = None, model_year: object = None) -> dict | None:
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
            year = _publication_year(first, model_year)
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
