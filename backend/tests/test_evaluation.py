"""The evaluation's metrics, on hand-made lists where the right answer is known."""

import json

from evaluation import run


def _list(*titles):
    return [{"title": title, "author": "A"} for title in titles]


def _row(a, b, none, popular=()):
    return {"lists": {"a1": a, "a2": a, "b1": b, "b2": b, "none": none}, "popular": list(popular)}


def test_overlap_separates_the_feeling_from_noise():
    changed = _row(_list("One", "Two", "Three"), _list("Four", "Five", "Six"), _list("One", "Seven", "Eight"), _list("X", "Y", "Z"))
    ignored = _row(_list("One", "Two", "Three"), _list("Three", "Two", "One: A Novel"), _list("One", "Two", "Three"), _list("X", "Y", "One"))
    found = {f"{title} — A": True for title in ("One", "Two", "Three", "Four", "Five", "One: A Novel", "Seven", "Eight")}
    found["Six — A"] = False

    metrics = run.compute_metrics([changed, ignored], found)

    overlap = metrics["overlap"]
    assert overlap["same_feeling_two_draws"]["mean"] == 1
    assert overlap["opposite_feelings"]["mean"] == 0.5
    assert overlap["difference"]["mean"] == 0.5
    assert metrics["empty_slots"] == 0
    assert metrics["found_on_open_library"]["not_found"] == ["Six — A"]


def test_published_metrics_match_the_saved_lists():
    data = json.loads(run.RESULTS.read_text(encoding="utf-8"))

    recomputed = run.compute_metrics(data["rows"], data["found"])

    assert json.loads(json.dumps(recomputed)) == data["metrics"]
