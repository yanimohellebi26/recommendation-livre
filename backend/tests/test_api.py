"""HTTP-level tests of the FastAPI app with the LLM and Open Library stubbed out.

Skipped when FastAPI is not installed; CI installs requirements.txt and runs them.
"""

import pytest

testclient = pytest.importorskip("fastapi.testclient")

LLM_RESULT = {
    "reply": "Three books for that feeling.",
    "books_titles": {"popular": "The Martian", "deep": "Solaris", "character": "Stoner"},
    "books_data": {
        "popular": {"title": "The Martian", "author": "Andy Weir", "year": "2011", "description": "Stranded on Mars."},
        "deep": {"title": "Solaris", "author": "Stanisław Lem", "year": "1961", "description": "A sentient ocean."},
        "character": {"title": "Stoner", "author": "John Williams", "year": "1965", "description": "A quiet life."},
    },
    "insights": {"popular": {"hook": "h", "why_match": "w", "reading_mood": "m", "confidence": 80}},
}


@pytest.fixture
def api(monkeypatch):
    import main
    from routes import chatbot

    async def fake_generate(title, feeling, mode, provider):
        return LLM_RESULT

    async def fake_book_info(title, author=None):
        if title == "The Martian":
            # The route passes the LLM's author along so Open Library can tell namesakes apart.
            assert author == "Andy Weir"
            return {
                "title": "The Martian",
                "author": "Andy Weir",
                "year": 2011,
                "description": "No description available.",
                "cover_url": "https://covers.openlibrary.org/b/id/1-L.jpg",
            }
        if title == "Solaris":
            return None
        raise RuntimeError("Open Library is down")

    monkeypatch.setattr(chatbot, "generate_recommendation", fake_generate)
    monkeypatch.setattr(chatbot, "get_book_info", fake_book_info)
    chatbot.recommendation_limiter.reset()
    yield testclient.TestClient(main.app), chatbot
    chatbot.recommendation_limiter.reset()


def _ask(client, **headers):
    return client.post(
        "/chatbot/",
        json={"title": "Project Hail Mary", "feeling": "Hopeful and curious"},
        headers=headers,
    )


def test_health(api):
    client, _ = api

    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert set(body["providers"]) == {"gemini", "openai"}


def test_recommendation_merges_open_library_and_llm_data(api):
    client, _ = api

    response = _ask(client)

    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Three books for that feeling."
    popular, deep, character = (body["books"][k] for k in ("popular", "deep", "character"))
    # Open Library hit: its cover is kept, its empty description is replaced by the LLM one.
    assert popular["cover_url"].endswith("/1-L.jpg")
    assert popular["description"] == "Stranded on Mars."
    # Open Library miss or failure: the LLM metadata is used, without a cover.
    assert deep == {"title": "Solaris", "author": "Stanisław Lem", "year": "1961", "description": "A sentient ocean.", "cover_url": None}
    assert character["title"] == "Stoner" and character["cover_url"] is None
    assert body["insights"]["popular"]["confidence"] == 80


def test_empty_title_is_rejected(api):
    client, _ = api

    response = client.post("/chatbot/", json={"title": "", "feeling": "sad"})

    assert response.status_code == 422


def test_provider_outage_maps_to_503(api, monkeypatch):
    client, chatbot = api

    async def provider_down(*_args):
        raise chatbot.ProviderUnavailableError("no key")

    monkeypatch.setattr(chatbot, "generate_recommendation", provider_down)

    assert _ask(client).status_code == 503


def test_rate_limit_returns_429_per_client(api, monkeypatch):
    client, chatbot = api
    monkeypatch.setattr(chatbot.recommendation_limiter, "max_requests", 2)

    assert _ask(client, **{"X-Forwarded-For": "203.0.113.7"}).status_code == 200
    assert _ask(client, **{"X-Forwarded-For": "203.0.113.7"}).status_code == 200
    blocked = _ask(client, **{"X-Forwarded-For": "203.0.113.7"})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1

    assert _ask(client, **{"X-Forwarded-For": "198.51.100.4"}).status_code == 200
