"""Does the reader's feeling change the recommendations, or only the book's genre?

For each of the 50 books in ``books.json``, two opposite feelings are sent twice each
through the real pipeline (Quick mode), plus one request without any feeling. Two draws of
the same request give the noise floor: the feeling matters only if lists for opposite
feelings share fewer books than lists for the same feeling.

    python -m evaluation.run               # about 250 Gemini calls, needs VERTEX_API_KEY
    python -m evaluation.run --resume      # only the Open Library checks still missing
    python -m evaluation.run --recompute   # metrics from the saved lists, no network
"""

import argparse
import asyncio
import json
import random
import time
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import mean

import httpx

from services import gpt
from services.openlibrary import OPEN_LIBRARY_BASE, get_book_info, get_source_record
from services.titles import is_same_title, title_core

HERE = Path(__file__).parent
RESULTS = HERE / "results.json"
RUNS = ("a1", "a2", "b1", "b2", "none")
LLM_PARALLEL = 25
LIBRARY_PARALLEL = 5
TOP = 10


def book_id(title: str) -> str:
    """Title without subtitle, so "Stoner" and "Stoner: A Novel" are one book."""
    return title_core(title.split(":")[0])


def shared(left: list[dict], right: list[dict]) -> float:
    """Share of the three books found in both lists."""
    return len({book_id(b["title"]) for b in left} & {book_id(b["title"]) for b in right}) / 3


def interval(values: list[float], draws: int = 5000) -> list[float]:
    """95 % bootstrap interval of the mean, resampling source books."""
    rng = random.Random(0)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(draws))
    return [round(means[int(draws * 0.025)], 3), round(means[int(draws * 0.975)], 3)]


def summary(values: list[float]) -> dict:
    return {"mean": round(mean(values), 3), "ci95": interval(values)}


def concentration(lists: list[list[dict]]) -> dict:
    counts = Counter(book_id(book["title"]) for books in lists for book in books)
    total = sum(counts.values())
    top = counts.most_common(TOP)
    return {
        "picks": total,
        "distinct": len(counts),
        "top10_share": round(sum(n for _, n in top) / total, 3) if total else None,
        "most_frequent": top[:5],
    }


def compute_metrics(rows: list[dict], found: dict[str, bool]) -> dict:
    same, opposite, without = [], [], []
    for row in rows:
        r = row["lists"]
        same.append(mean([shared(r["a1"], r["a2"]), shared(r["b1"], r["b2"])]))
        opposite.append(mean(shared(r[a], r[b]) for a in ("a1", "a2") for b in ("b1", "b2")))
        without.append(mean(shared(r[run], r["none"]) for run in RUNS[:4]))

    with_subject = [row for row in rows if len(row["popular"]) == 3]
    feeling = [concentration([row["lists"][run] for row in rows]) for run in ("a1", "b1")]
    picks = [found[key(b)] for row in rows for run in RUNS for b in row["lists"][run]]
    return {
        "books": len(rows),
        "overlap": {
            "same_feeling_two_draws": summary(same),
            "opposite_feelings": summary(opposite),
            "difference": summary([s - o for s, o in zip(same, opposite, strict=True)]),
            "with_feeling_vs_without": summary(without),
            "with_feeling_vs_popular_same_subject": summary(
                [mean(shared(row["lists"][run], row["popular"]) for run in RUNS[:4]) for row in with_subject]
            ),
        },
        "empty_slots": sum(3 - len(row["lists"][run]) for row in rows for run in RUNS),
        "found_on_open_library": {
            "picks": len(picks),
            "share_of_picks": round(mean(picks), 3),
            "distinct_books": len(found),
            "share_of_distinct_books": round(mean(found.values()), 3),
            "not_found": sorted(k for k, ok in found.items() if not ok),
        },
        "concentration_per_50_lists": {
            "with_feeling_a": feeling[0],
            "with_feeling_b": feeling[1],
            "without_feeling": concentration([row["lists"]["none"] for row in rows]),
            "popular_same_subject": {
                "lists": len(with_subject),
                **concentration([row["popular"] for row in with_subject]),
            },
        },
    }


def key(book: dict) -> str:
    return f"{book['title']} — {book['author'] or 'unknown'}"


async def collect() -> dict:
    llm_slots, library_slots = asyncio.Semaphore(LLM_PARALLEL), asyncio.Semaphore(LIBRARY_PARALLEL)
    sources: dict[str, asyncio.Task] = {}
    models: Counter = Counter()

    async def source_once(title: str) -> dict | None:
        async def fetch():
            async with library_slots:
                return await get_source_record(title)

        if title not in sources:
            sources[title] = asyncio.create_task(fetch())
        return await sources[title]

    gpt.get_source_record = source_once  # one Open Library request per book instead of five

    async def ask(title: str, feeling: str | None) -> list[dict]:
        await source_once(title)
        for attempt in range(3):
            try:
                async with llm_slots:
                    result = await gpt.generate_recommendation(title, feeling, "flash", "gemini")
                break
            except (gpt.ProviderUnavailableError, gpt.LLMResponseError):
                if attempt == 2:
                    raise
                await asyncio.sleep(2 * (attempt + 1))
        models[result["model"]] += 1
        return [{"title": b["title"], "author": b["author"]} for b in result["books_data"].values() if b]

    async def popular(title: str) -> list[dict]:
        """Baseline without a model: the most-read books sharing the source's first subject."""
        source = await source_once(title)
        if not source or not source["subjects"]:
            return []
        params = {"subject": source["subjects"][0], "sort": "readinglog", "limit": 20, "fields": "title,author_name"}
        async with library_slots, httpx.AsyncClient(timeout=20) as client:
            response = await client.get(f"{OPEN_LIBRARY_BASE}/search.json", params=params)
        docs = response.json().get("docs", []) if response.status_code == 200 else []
        books = [
            {"title": doc["title"], "author": (doc.get("author_name") or [None])[0]}
            for doc in docs
            if not is_same_title(title, doc["title"], source["author"])
        ]
        return books[:3]

    async def row(title: str, a: str, b: str) -> dict:
        *lists, baseline = await asyncio.gather(*[ask(title, f) for f in (a, a, b, b, None)], popular(title))
        return {
            "title": title,
            "feelings": [a, b],
            "source_record": (await source_once(title)) is not None,
            "lists": dict(zip(RUNS, lists, strict=True)),
            "popular": baseline,
        }

    books = json.loads((HERE / "books.json").read_text(encoding="utf-8"))
    rows = await asyncio.gather(*[row(*book) for book in books])
    data = {"date": date.today().isoformat(), "mode": "flash", "models": dict(models), "rows": rows, "found": {}}
    save(data)  # the paid part is done: an interruption below costs nothing, see --resume
    await check_books(data)
    return data


async def check_books(data: dict) -> None:
    """Look up on Open Library every recommended book not checked yet."""
    slots = asyncio.Semaphore(LIBRARY_PARALLEL)
    books = {key(b): b for row in data["rows"] for run in RUNS for b in row["lists"][run]}

    async def check(name: str, book: dict) -> None:
        async with slots:
            # A second try, so that a network failure is not counted as an unknown book.
            found = await get_book_info(book["title"], book["author"]) or await get_book_info(book["title"], book["author"])
        data["found"][name] = bool(found)
        if len(data["found"]) % 25 == 0:
            save(data)

    await asyncio.gather(*[check(name, book) for name, book in books.items() if name not in data["found"]])
    data["found"] = dict(sorted(data["found"].items()))


def save(data: dict) -> None:
    RESULTS.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--recompute", action="store_true", help="recompute the metrics from results.json")
    parser.add_argument("--resume", action="store_true", help="finish the Open Library checks of results.json")
    args = parser.parse_args()

    start = time.monotonic()
    if args.recompute or args.resume:
        data = json.loads(RESULTS.read_text(encoding="utf-8"))
        if args.resume:
            asyncio.run(check_books(data))
    else:
        data = asyncio.run(collect())
    data["metrics"] = compute_metrics(data["rows"], data["found"])
    save(data)
    print(json.dumps({"models": data["models"], **data["metrics"]}, ensure_ascii=False, indent=2))
    print(f"{time.monotonic() - start:.0f} s")


if __name__ == "__main__":
    main()
