"""HTTP-level tests of the FastAPI app with the LLM and Open Library stubbed out.

Skipped when FastAPI is not installed; CI installs requirements.txt and runs them.
"""

import pytest

testclient = pytest.importorskip("fastapi.testclient")

LLM_RESULT = {
    "reply": "Three books for that feeling.",
    "books_data": {
        "popular": {"title": "The Martian", "author": "Andy Weir", "year": "2011", "description": "Stranded on Mars."},
        "deep": {"title": "Solaris", "author": "Stanisław Lem", "year": "1961", "description": "A sentient ocean."},
        "character": {"title": "Stoner", "author": "John Williams", "year": "1965", "description": "A quiet life."},
    },
    "insights": {"popular": {"hook": "h", "why_match": "w", "reading_mood": "m", "confidence": 80}},
    "model": "some-model",
}


@pytest.fixture
def api(monkeypatch):
    import main
    from routes import chatbot

    async def fake_generate(title, feeling, mode, provider):
        return LLM_RESULT

    async def fake_book_info(title, author=None, model_year=None):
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
    for name in ("RENDER", "VERCEL", "TRUSTED_IP_HEADER"):
        monkeypatch.delenv(name, raising=False)
    limiters = (chatbot.recommendation_limiter, chatbot.daily_limiter)
    for limiter in limiters:
        limiter.reset()
    yield testclient.TestClient(main.app), chatbot
    for limiter in limiters:
        limiter.reset()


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
    assert popular["verified"] is True
    # Open Library miss or failure: the LLM metadata is used, without a cover, and flagged.
    assert deep == {
        "title": "Solaris",
        "author": "Stanisław Lem",
        "year": "1961",
        "description": "A sentient ocean.",
        "cover_url": None,
        "verified": False,
    }
    assert character["title"] == "Stoner" and character["verified"] is False
    assert body["insights"]["popular"]["confidence"] == 80
    # The answer names the model that wrote it, so a fallback is never silent.
    assert body["model"] == "some-model"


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


def test_forged_forwarded_for_does_not_bypass_the_limit(api, monkeypatch):
    client, chatbot = api
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setattr(chatbot.recommendation_limiter, "max_requests", 10)

    def ask(i, address):
        return _ask(client, **{"X-Forwarded-For": f"203.0.113.{i}", "CF-Connecting-IP": address})

    answers = [ask(i, "198.51.100.4") for i in range(11)]

    assert [answer.status_code for answer in answers] == [200] * 10 + [429]
    assert int(answers[-1].headers["Retry-After"]) >= 1
    # Another real address has its own quota.
    assert ask(1, "198.51.100.5").status_code == 200


def test_daily_cap_is_shared_by_all_clients(api, monkeypatch):
    client, chatbot = api
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setattr(chatbot.daily_limiter, "max_requests", 3)

    # An invalid request never reaches the LLM, so it does not count.
    assert client.post("/chatbot/", json={}).status_code == 422
    answers = [_ask(client, **{"CF-Connecting-IP": f"198.51.100.{i}"}) for i in range(4)]

    assert [answer.status_code for answer in answers] == [200, 200, 200, 429]
    assert "daily limit" in answers[-1].json()["detail"]
