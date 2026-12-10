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
