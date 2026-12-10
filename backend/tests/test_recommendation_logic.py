"""Regression tests for the recommendation core: LLM payload normalisation and provider routing.

No network and no API key needed: provider calls are replaced with stubs.
"""

import asyncio

import pytest

from services import gpt


def _book(title: str, author: str = "Some Author") -> dict:
    return {"title": title, "author": author, "year": 1990, "description": "A book."}


def test_source_book_and_its_editions_are_never_recommended():
    payload = {
        "reply": "Here you go.",
        "books": {
            "popular": _book("CENT ANS DE SOLITUDE"),
            "deep": _book("Cent ans de solitude (édition poche)"),
            "character": _book("Chronique d'une mort annoncée", "Gabriel García Márquez"),
        },
    }

    result = gpt._normalize_payload(payload, source_title="Cent ans de solitude")

    assert result["books_titles"] == {
        "popular": None,
        "deep": None,
        "character": "Chronique d'une mort annoncée",
    }
    assert result["books_data"]["character"]["author"] == "Gabriel García Márquez"
    assert result["books_data"]["character"]["year"] == "1990"


def test_duplicates_are_dropped_and_gaps_filled_from_fallback_titles():
    payload = {
        "reply": "Three picks.",
        "books": {"popular": _book("Beloved"), "deep": _book("beloved")},
    }

    result = gpt._normalize_payload(
        payload,
        source_title="Sula",
        fallback_titles=["Sula", "The Bluest Eye", "Beloved", "Jazz"],
    )

    assert result["books_titles"] == {
        "popular": "Beloved",
        "deep": "The Bluest Eye",
        "character": "Jazz",
    }
    assert result["books_data"]["deep"] == {
        "title": "The Bluest Eye",
        "author": None,
        "year": None,
        "description": None,
    }


def test_missing_reply_and_insights_get_safe_defaults():
    result = gpt._normalize_payload({"reply": "   ", "books": {}}, source_title="Dune")

    assert result["reply"]
    assert result["books_titles"] == {"popular": None, "deep": None, "character": None}
    for key in ("popular", "deep", "character"):
        insight = result["insights"][key]
        assert set(insight) == {"hook", "why_match", "reading_mood", "confidence"}
        assert all(isinstance(insight[field], str) and insight[field] for field in ("hook", "why_match", "reading_mood"))


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (85, 85),
        (85.9, 85),
        ("85", 85),
        ("85%", 85),
        ("90.5", 90),
        (150, 100),
        (-3, 0),
        (True, 0),
        ("high", 72),
        (None, 72),
    ],
)
def test_confidence_is_parsed_and_clamped(raw, expected):
    payload = {"books": {}, "insights": {"popular": {"confidence": raw}}}

    result = gpt._normalize_payload(payload, source_title="Dune")

    assert result["insights"]["popular"]["confidence"] == expected


@pytest.mark.parametrize("raw", ["not json", "[1, 2, 3]", '"just a string"'])
def test_invalid_llm_output_raises_response_error(raw):
    with pytest.raises(gpt.LLMResponseError):
        gpt._parse_json_or_raise(raw)


def test_gemini_failure_falls_back_to_openai(monkeypatch):
    calls = []

    async def gemini_down(title, feeling, mode):
        calls.append("gemini")
        raise gpt.ProviderUnavailableError("quota exceeded")

    async def openai_ok(title, feeling, mode):
        calls.append("openai")
        return {"provider": "openai", "title": title, "mode": mode}

    monkeypatch.setattr(gpt, "_generate_with_gemini", gemini_down)
    monkeypatch.setattr(gpt, "_generate_with_openai", openai_ok)

    result = asyncio.run(gpt.generate_recommendation("Dune", "awe", "deep", "gemini"))

    assert calls == ["gemini", "openai"]
    assert result == {"provider": "openai", "title": "Dune", "mode": "deep"}


def test_openai_provider_does_not_touch_gemini(monkeypatch):
    async def gemini_must_not_run(*_args):
        raise AssertionError("Gemini should not be called")

    async def openai_ok(title, feeling, mode):
        return {"provider": "openai"}

    monkeypatch.setattr(gpt, "_generate_with_gemini", gemini_must_not_run)
    monkeypatch.setattr(gpt, "_generate_with_openai", openai_ok)

    assert asyncio.run(gpt.generate_recommendation("Dune", "awe", "flash", "openai")) == {"provider": "openai"}


def test_without_any_api_key_the_provider_is_reported_unavailable(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    assert gpt.provider_status() == {"gemini": False, "openai": False}
    with pytest.raises(gpt.ProviderUnavailableError):
        asyncio.run(gpt.generate_recommendation("Dune", "awe", "flash", "auto"))


@pytest.mark.parametrize(
    ("provider", "mode"),
    [("anthropic", "flash"), ("gemini", "slow")],
)
def test_invalid_provider_or_mode_is_rejected(provider, mode):
    with pytest.raises(ValueError):
        asyncio.run(gpt.generate_recommendation("Dune", "awe", mode, provider))


def test_image_payload_accepts_data_urls_and_rejects_garbage():
    assert gpt._ensure_base64_payload("data:image/png;base64,aGVsbG8=") == "aGVsbG8="
    assert gpt._ensure_base64_payload("aGVsbG8=") == "aGVsbG8="
    with pytest.raises(ValueError):
        gpt._ensure_base64_payload("not base64 at all!")
