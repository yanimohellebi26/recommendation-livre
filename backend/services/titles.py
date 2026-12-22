"""Title comparison: is a candidate the book the reader named, under another edition or form?"""

import re
import unicodedata

_ARTICLES = {"the", "a", "an", "le", "la", "les", "l", "un", "une", "el", "los", "las", "il", "der", "die", "das"}

# Works about, or derived from, another book. Only meaningful next to that book's title.
_DERIVATIVE = re.compile(
    r"\b(sparknotes?|cliffs ?notes?|york notes|study guide|reading guide|teacher s guide|lesson plans?|summary|"
    r"analysis|adaptation|adapted|abridged|graphic novel|companion|screenplay|workbook)\b"
)


def normalize(text: object) -> str:
    """Lowercase ASCII words only, so "Saint-Exupéry" and "saint exupery" compare equal."""
    ascii_text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", ascii_text.lower()).strip()


def title_core(title: object) -> str:
    """Normalized title without its bracketed notes ("(adaptation)") and leading article.

    A title in another script ("雪国") has no ASCII form and is compared as written.
    """
    text = str(title or "")
    words = (normalize(re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", text)) or normalize(text) or text.casefold()).split()
    if len(words) > 1 and words[0] in _ARTICLES:
        words = words[1:]
    return " ".join(words)


def same_work(left: str, right: str) -> bool:
    """Same title, give or take a subtitle on one side, an article or a bracketed note."""
    a, b = title_core(left), title_core(right)
    if not a or not b:
        return False
    # Never head against head: "Star Wars: X" and "Star Wars: Y" are different books.
    return a == b or a == title_core(right.split(":")[0]) or title_core(left.split(":")[0]) == b


def is_same_title(source: str, candidate: str, author: str | None = None) -> bool:
    """True when ``candidate`` is the source book, one of its editions, or a guide to it.

    ``author`` is the source book's author, to recognise "George Orwell's 1984".
    """
    if same_work(source, candidate):
        return True

    a, b = title_core(source), normalize(candidate)
    if not a or not b:
        return False
    core = title_core(candidate)
    # Long titles are distinctive enough for one to contain the other.
    if (len(a) > 10 and f" {a} " in f" {b} ") or (len(core) > 10 and f" {core} " in f" {a} "):
        return True
    if f" {a} " not in f" {b} ":
        return False
    if _DERIVATIVE.search(b):
        return True
    extra = set(b.split()) - set(a.split()) - set(normalize(author).split()) - {"s", "by"} - _ARTICLES
    return not extra
