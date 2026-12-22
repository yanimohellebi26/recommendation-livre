"""The record sent to the model describes the book the reader named, and only that one.

The Open Library answers below are shortened copies of real ones (2026-12-22).
"""

import asyncio

import httpx
import pytest

from services import openlibrary

NIGHT_CIRCUS = [
    {
        "title": "The Night Circus",
        "author_name": ["Erin Morgenstern"],
        "first_publish_year": 2011,
        "readinglog_count": 1500,
        "subject": [
            "New York Times bestseller", "Fiction", "Magicians", "Circus", "nyt:hardcover_fiction=2011-12-24",
            "Magic", "Large type books", "Fiction, fantasy, historical", "circus",
        ],
    },
    {"title": "The night circus", "author_name": ["Ben Gazzara"], "first_publish_year": 1958, "readinglog_count": 1},
    {"title": "Nights at the circus", "author_name": ["Angela Carter"], "readinglog_count": 9000, "subject": ["Wings"]},
]

NORWEGIAN_WOOD = [
    {"title": "Norwegian Wood", "author_name": ["Lars Mytting"], "first_publish_year": 2015, "readinglog_count": 7, "subject": ["Fuelwood"]},
    {"title": "Norwegian wood", "author_name": ["村上春樹"], "first_publish_year": 2013, "readinglog_count": 161},
    {"title": "Norwegian Wood", "author_name": ["村上春樹"], "first_publish_year": 2007, "readinglog_count": 29, "subject": ["Coming-of-age", "Grief"]},
]

THE_STRANGER = [
    {"title": "The Stranger", "author_name": ["Harlan Coben"], "readinglog_count": 185},
    {"title": "The Stranger", "author_name": ["Katherine Applegate"], "readinglog_count": 45},
]

NINETEEN_EIGHTY_FOUR = [
    {"title": "1984 (adaptation)", "author_name": ["George Orwell"], "readinglog_count": 40},
    {"title": "1984", "author_name": ["George Orwell"], "first_publish_year": 1949, "readinglog_count": 5000,
     "subject": ["censorship", "Reading Level-Grade 11", "Pr6029.r8 n49 2003", "Novela política", "George Orwell"]},
    {"title": "SparkNotes for 1984 by George Orwell", "author_name": ["SparkNotes"], "readinglog_count": 9000},
]


@pytest.fixture
def serve(monkeypatch):
    requests = []

    def install(response: httpx.Response):
        real_client = httpx.AsyncClient

        def handler(request):
            requests.append(request)
            return response

        monkeypatch.setattr(
            openlibrary.httpx, "AsyncClient", lambda **kwargs: real_client(**kwargs, transport=httpx.MockTransport(handler))
        )
        return requests

    return install


def test_subjects_are_requested_and_cleaned(serve):
    requests = serve(httpx.Response(200, json={"docs": NIGHT_CIRCUS}))

    record = asyncio.run(openlibrary.get_source_record("night circus"))

    fields = requests[0].url.params["fields"].split(",")
    assert {"title", "author_name", "first_publish_year", "subject"} <= set(fields)
    assert record == {
        "title": "The Night Circus",
        "author": "Erin Morgenstern",
        "year": 2011,
        "subjects": ["Magicians", "Circus", "Magic", "Fiction, fantasy, historical"],
    }


def test_adaptations_and_guides_are_not_the_source(serve):
    serve(httpx.Response(200, json={"docs": NINETEEN_EIGHTY_FOUR}))

    record = asyncio.run(openlibrary.get_source_record("1984"))

    assert (record["author"], record["subjects"]) == ("George Orwell", ["censorship"])


def test_the_most_read_author_wins_and_their_records_are_merged(serve):
    serve(httpx.Response(200, json={"docs": NORWEGIAN_WOOD}))

    record = asyncio.run(openlibrary.get_source_record("Norwegian Wood"))

    assert record == {"title": "Norwegian wood", "author": "村上春樹", "year": 2007, "subjects": ["Coming-of-age", "Grief"]}


@pytest.mark.parametrize(
    "response",
    [
        # Several plausible books: no record rather than a guess.
        httpx.Response(200, json={"docs": THE_STRANGER}),
        httpx.Response(200, json={"docs": [NIGHT_CIRCUS[2]]}),
        httpx.Response(200, json={"docs": []}),
        httpx.Response(503),
        httpx.Response(200, text="<html>"),
    ],
)
def test_no_match_or_failure_gives_no_record(serve, response):
    serve(response)

    assert asyncio.run(openlibrary.get_source_record("The Night Circus")) is None
