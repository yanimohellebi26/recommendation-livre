"""Open Library client tests, served by an in-memory httpx transport (no network)."""

import asyncio

import httpx
import pytest

from services import openlibrary


@pytest.fixture
def serve(monkeypatch):
    """Route every httpx.AsyncClient created by the module to ``handler``."""

    def install(handler):
        real_client = httpx.AsyncClient

        def client_factory(*args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            return real_client(*args, **kwargs)

        monkeypatch.setattr(openlibrary.httpx, "AsyncClient", client_factory)
        monkeypatch.setattr(openlibrary, "_RETRY_DELAY", 0)

    return install


def test_book_info_combines_search_result_and_work_description(serve):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/search.json":
            assert request.url.params["title"] == "Dune"
            return httpx.Response(
                200,
                json={
                    "docs": [
                        {
                            "key": "/works/OL893415W",
                            "title": "Dune",
                            "author_name": ["Frank Herbert"],
                            "first_publish_year": 1965,
                            "cover_i": 42,
                        }
                    ]
                },
            )
        if request.url.path == "/works/OL893415W.json":
            return httpx.Response(200, json={"description": {"type": "/type/text", "value": "  Spice and sand.  "}})
        return httpx.Response(404)

    serve(handler)

    assert asyncio.run(openlibrary.get_book_info("Dune")) == {
        "title": "Dune",
        "author": "Frank Herbert",
        "year": 1965,
        "description": "Spice and sand.",
        "cover_url": "https://covers.openlibrary.org/b/id/42-L.jpg",
    }


def test_unknown_title_returns_none(serve):
    serve(lambda request: httpx.Response(200, json={"docs": []}))

    assert asyncio.run(openlibrary.get_book_info("zzzz no such book")) is None


def test_server_errors_are_retried_then_defaults_fill_missing_fields(serve):
    calls = {"search": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["search"] += 1
        if calls["search"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={"docs": [{"title": "Untitled Draft"}]})

    serve(handler)

    result = asyncio.run(openlibrary.get_book_info("Untitled Draft"))

    assert calls["search"] == 2
    assert result == {
        "title": "Untitled Draft",
        "author": "Unknown author",
        "year": "Unknown year",
        "description": "No description available.",
        "cover_url": None,
    }


def test_persistent_outage_returns_none(serve):
    serve(lambda request: httpx.Response(500))

    assert asyncio.run(openlibrary.get_book_info("Dune")) is None


def _doc(title, author, editions, cover=None, key=None):
    return {"key": key, "title": title, "author_name": [author], "edition_count": editions, "cover_i": cover}


def test_author_is_searched_and_the_canonical_work_beats_spin_offs(serve):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/search.json"
        assert request.url.params["author"] == "Paulo Coelho"
        return httpx.Response(
            200,
            json={
                "docs": [
                    _doc("The Alchemist Graphic Novel", "Paulo Coelho", 3, cover=1),
                    _doc("The Alchemist", "Paulo Coelho", 90),
                    _doc("the alchemist", "Paulo Coelho (Author)", 12, cover=7),
                    _doc("The Alchemist", "Paulo Coelho", 2, cover=8),
                ]
            },
        )

    serve(handler)

    result = asyncio.run(openlibrary.get_book_info("The Alchemist", "Paulo Coelho"))

    # Exact title with a cover and the most editions; the role note is dropped from the name.
    assert result["cover_url"] == "https://covers.openlibrary.org/b/id/7-L.jpg"
    assert result["author"] == "Paulo Coelho"


def test_title_only_fallback_keeps_the_same_author(serve):
    searches = []

    def handler(request: httpx.Request) -> httpx.Response:
        searches.append(dict(request.url.params))
        if "author" in request.url.params:
            return httpx.Response(200, json={"docs": []})
        return httpx.Response(
            200,
            json={
                "docs": [
                    _doc("The Alchemist", "Ben Jonson", 300, cover=1),
                    _doc("The Alchemist", "Paulo Coelho", 150, cover=2),
                ]
            },
        )

    serve(handler)

    result = asyncio.run(openlibrary.get_book_info("The Alchemist", "Paulo Coelho Jr."))

    assert [s.get("author") for s in searches] == ["Paulo Coelho Jr.", None]
    assert result["author"] == "Paulo Coelho"


def test_a_namesake_by_another_author_is_not_returned(serve):
    def handler(request: httpx.Request) -> httpx.Response:
        if "author" in request.url.params:
            return httpx.Response(200, json={"docs": []})
        return httpx.Response(200, json={"docs": [_doc("The Alchemist", "Ben Jonson", 300, cover=1)]})

    serve(handler)

    assert asyncio.run(openlibrary.get_book_info("The Alchemist", "Paulo Coelho")) is None


@pytest.mark.parametrize(
    ("first", "editions", "model_year", "expected"),
    [
        (2015, [2015, 2020, 2021], "2020", 2020),  # Addie LaRue: one misdated edition
        (1936, [1936, 1957, 1958], "1957", 1957),  # On the Beach
        (2020, [2020], "1994", 1994),  # The Memory Police: the translation has its own record
        (1965, [1965, 1973], "1965", 1965),
        (1965, [1965, 1973], "1970", 1965),  # no edition carries the model's year
        (1965, [1965, 1973], None, 1965),
        (1965, [1965, 1973], "around 1960", 1965),
        (None, [], "1961", 1961),
        (None, [], None, "Unknown year"),
    ],
)
def test_publication_year_ignores_a_misdated_edition(first, editions, model_year, expected):
    doc = {"first_publish_year": first, "publish_year": editions}
    assert openlibrary._publication_year(doc, model_year) == expected
