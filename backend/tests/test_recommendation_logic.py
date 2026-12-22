"""Regression tests for the recommendation core: LLM payload normalisation and provider routing.

No network and no API key needed: provider calls and Open Library are replaced with stubs.
"""

import asyncio

import pytest

from services import gpt
from services.titles import is_same_title


def _book(title: str, author: str = "Some Author") -> dict:
    return {"title": title, "author": author, "year": 1990, "description": "A book."}


def _titles(result: dict) -> dict:
    return {key: book and book["title"] for key, book in result["books_data"].items()}


ORWELL = {"title": "1984", "author": "George Orwell", "year": 1949, "subjects": ["censorship", "surveillance"]}


@pytest.fixture
def llm(monkeypatch):
    """Queue Gemini answers and record the prompts; the source record is Orwell's 1984."""

    class Fake:
        answers: list = []
        prompts: list = []

    fake = Fake()
    fake.answers, fake.prompts = [], []

    async def source_record(title):
        return ORWELL

    async def ask_gemini(prompt, mode):
        fake.prompts.append(prompt)
        answer = fake.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer, "gemini-test"

    async def ask_openai(prompt, mode):
        raise gpt.ProviderUnavailableError("no key")

    monkeypatch.setattr(gpt, "get_source_record", source_record)
    monkeypatch.setattr(gpt, "_ask_gemini", ask_gemini)
    monkeypatch.setattr(gpt, "_ask_openai", ask_openai)
    return fake


@pytest.mark.parametrize(
    ("source", "candidate"),
    [
        ("Cent ans de solitude", "CENT ANS DE SOLITUDE"),
        ("Cent ans de solitude", "Cent ans de solitude, édition poche"),
        ("1984", "1984 (adaptation)"),
        ("1984", "SparkNotes for 1984 by George Orwell"),
        ("1984", "George Orwell's 1984"),
        ("1984", "1984: The Graphic Novel"),
        ("night circus", "The Night Circus"),
        ("Dune", "Dune: Deluxe Edition"),
        ("雪国", "雪国"),
    ],
)
def test_editions_adaptations_and_guides_are_the_source_book(source, candidate):
    author = "George Orwell" if source == "1984" else None
    assert is_same_title(source, candidate, author)


@pytest.mark.parametrize(
    ("source", "candidate"),
    [
        ("1984", "Brave New World"),
        ("雪国", "Ἰλιάς"),
        ("Dune", "Dune Messiah"),
        ("It", "It Ends with Us"),
        ("Emma", "Emma Brown"),
        ("Star Wars: Thrawn", "Star Wars: Bloodline"),
        ("The Stranger", "The Stranger Beside Me"),
    ],
)
def test_other_books_with_a_close_title_are_kept(source, candidate):
    assert not is_same_title(source, candidate)


def test_rejected_and_repeated_books_leave_no_book_and_no_insight():
    insight = {"hook": "About the rejected book", "why_match": "w", "reading_mood": "m", "confidence": 90}
    payload = {
        "reply": "Three picks.",
        "books": {"popular": _book("Beloved"), "deep": _book("beloved"), "character": _book("Sula (edition)")},
        "insights": {"popular": insight, "deep": insight, "character": insight},
    }

    result = gpt._normalize_payload(payload, source_title="Sula")

    assert _titles(result) == {"popular": "Beloved", "deep": None, "character": None}
    assert result["insights"]["popular"]["confidence"] == 90
    assert result["insights"]["deep"] is None and result["insights"]["character"] is None


def test_what_the_model_did_not_write_stays_empty():
    result = gpt._normalize_payload({"reply": "   ", "books": {"popular": "Hyperion"}}, source_title="Dune")

    assert result["reply"] is None
    assert result["books_data"]["popular"] == {"title": "Hyperion", "author": None, "year": None, "description": None}
    assert result["insights"]["popular"] == {"hook": None, "why_match": None, "reading_mood": None, "confidence": None}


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
        ("-3", 0),
        (True, None),
        ("high", None),
        (None, None),
    ],
)
def test_confidence_is_parsed_and_clamped_but_never_invented(raw, expected):
    payload = {"books": {"popular": _book("Hyperion")}, "insights": {"popular": {"confidence": raw}}}

    result = gpt._normalize_payload(payload, source_title="Dune")

    assert result["insights"]["popular"]["confidence"] == expected


def test_empty_and_rejected_slots_are_asked_again_once(llm):
    llm.answers = [
        {
            "reply": "Hello.",
            "books": {"popular": _book("Brave New World"), "deep": _book("1984 (adaptation)")},
            "insights": {"deep": {"hook": "About the adaptation", "confidence": 95}},
        },
        {
            "books": {"deep": _book("We"), "character": _book("SparkNotes for 1984 by George Orwell")},
            "insights": {"deep": {"hook": "About We"}},
        },
    ]

    result = asyncio.run(gpt.generate_recommendation("1984", "dread"))

    # No third request: the slot the model could not fill stays empty.
    assert len(llm.prompts) == 2
    assert _titles(result) == {"popular": "Brave New World", "deep": "We", "character": None}
    assert result["insights"]["deep"] == {"hook": "About We", "why_match": None, "reading_mood": None, "confidence": None}
    assert result["insights"]["character"] is None
    assert "deep, character" in llm.prompts[1] and "Brave New World" in llm.prompts[1]
    assert result["reply"] == "Hello." and result["model"] == "gemini-test"


def test_a_complete_answer_is_not_asked_again(llm):
    llm.answers = [{"books": {"popular": _book("A"), "deep": _book("B"), "character": _book("C")}}]

    asyncio.run(gpt.generate_recommendation("1984", "dread"))

    assert len(llm.prompts) == 1


def test_a_failed_second_request_keeps_the_first_picks(llm):
    llm.answers = [{"books": {"popular": _book("We")}}, gpt.ProviderUnavailableError("quota")]

    result = asyncio.run(gpt.generate_recommendation("1984", "dread"))

    assert _titles(result) == {"popular": "We", "deep": None, "character": None}


def test_no_usable_book_at_all_is_an_error(llm):
    llm.answers = [{"books": {}}, {"books": {"popular": _book("1984")}}]

    with pytest.raises(gpt.LLMResponseError):
        asyncio.run(gpt.generate_recommendation("1984", "dread"))


def test_prompt_carries_the_source_record_and_its_subjects(llm):
    llm.answers = [{"books": {"popular": _book("A"), "deep": _book("B"), "character": _book("C")}}]

    asyncio.run(gpt.generate_recommendation("1984", "dread"))

    prompt = llm.prompts[0]
    assert '"author": "George Orwell"' in prompt
    assert '"subjects": ["censorship", "surveillance"]' in prompt
    assert "<reader_feeling>dread</reader_feeling>" in prompt


@pytest.mark.parametrize("raw", ["not json", "[1, 2, 3]", '"just a string"'])
def test_invalid_llm_output_raises_response_error(raw):
    with pytest.raises(gpt.LLMResponseError):
        gpt._parse_json_or_raise(raw)


@pytest.mark.parametrize("provider", ["auto", "gemini"])
def test_gemini_failure_falls_back_to_openai_and_says_so(monkeypatch, llm, provider):
    llm.answers = [gpt.ProviderUnavailableError("quota exceeded")]

    async def openai_ok(prompt, mode):
        return {"books": {"popular": _book("A"), "deep": _book("B"), "character": _book("C")}}, "openai-test"

    monkeypatch.setattr(gpt, "_ask_openai", openai_ok)

    result = asyncio.run(gpt.generate_recommendation("1984", "awe", "deep", provider))

    assert len(llm.prompts) == 1
    assert result["model"] == "openai-test"


def test_openai_provider_does_not_touch_gemini(llm):
    with pytest.raises(gpt.ProviderUnavailableError):
        asyncio.run(gpt.generate_recommendation("1984", "awe", "flash", "openai"))

    assert llm.prompts == []


def test_without_any_api_key_the_provider_is_reported_unavailable(monkeypatch):
    async def no_record(title):
        return None

    monkeypatch.setattr(gpt, "get_source_record", no_record)
    for name in ("VERTEX_API_KEY", "GEMINI_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(name, raising=False)

    assert gpt.provider_status() == {"gemini": False, "openai": False}
    assert gpt.active_models() == {}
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
