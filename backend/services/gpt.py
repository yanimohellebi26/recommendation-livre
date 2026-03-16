import json
import os
import asyncio
from typing import Any
import base64
import re
import unicodedata
from pathlib import Path

import httpx

from dotenv import load_dotenv

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover
    genai = None


load_dotenv()
load_dotenv(Path(__file__).resolve().parents[1] / ".env")


OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
GEMINI_FLASH_MODEL = os.getenv("GEMINI_FLASH_MODEL", "gemini-2.5-flash")
GEMINI_DEEP_MODEL = os.getenv("GEMINI_DEEP_MODEL", "gemini-2.5-pro")
DEFAULT_LLM_PROVIDER = os.getenv("DEFAULT_LLM_PROVIDER", "gemini")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))


class ProviderUnavailableError(RuntimeError):
    """Raised when an LLM provider is temporarily unavailable."""


class LLMResponseError(RuntimeError):
    """Raised when an LLM returns an invalid response payload."""


def _create_openai_client() -> Any:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ProviderUnavailableError("OPENAI_API_KEY is missing")

    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=api_key, timeout=LLM_TIMEOUT_SECONDS)


async def _fetch_openlibrary_context(title: str) -> list[dict[str, str]]:
    """Fetch lightweight web context from Open Library to ground recommendations."""
    base_url = "https://openlibrary.org/search.json"
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(base_url, params={"title": title})
            response.raise_for_status()
            docs = response.json().get("docs", [])[:10]
    except Exception:
        return []

    context: list[dict[str, str]] = []
    for doc in docs:
        book_title = doc.get("title")
        author_names = doc.get("author_name") or []
        year = doc.get("first_publish_year")
        if book_title:
            context.append(
                {
                    "title": str(book_title),
                    "author": str(author_names[0]) if author_names else "",
                    "year": str(year) if year else "",
                    "subjects": ", ".join((doc.get("subject") or [])[:4]),
                }
            )

    return context


def _normalize_title(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    normalized = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    normalized = normalized.lower().strip()
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _is_same_title(source_title: str, candidate_title: str) -> bool:
    left = _normalize_title(source_title)
    right = _normalize_title(candidate_title)
    if not left or not right:
        return False
    if left == right:
        return True
    # Catch common variants with subtitle additions.
    return (left in right and len(left) > 10) or (right in left and len(right) > 10)


def _build_prompt(title: str, feeling: str, mode: str) -> str:
    depth_instruction = (
        "In-depth analysis across 4 axes: themes, writing style, character arc, emotional impact."
        if mode == "deep"
        else "Clear and concise analysis, but precise."
    )

    return f"""
You are an expert literary advisor.

The user loved the book: {title}
What they liked: {feeling}

Absolute rule: NEVER recommend the same book ({title}), or a simple variant of its title.

Return ONLY valid JSON (no markdown) following this exact schema:
{{
    "reply": "An engaging, well-structured English text introducing the recommendations",
    "books": {{
        "popular": {{
            "title": "Book Title",
            "author": "Author Name",
            "year": 1999,
            "description": "A compelling 2-3 sentence description that makes the reader want to pick up this book. Give a taste of the story without spoilers."
        }},
        "deep": {{
            "title": "Book Title",
            "author": "Author Name",
            "year": 1999,
            "description": "A compelling 2-3 sentence description."
        }},
        "character": {{
            "title": "Book Title",
            "author": "Author Name",
            "year": 1999,
            "description": "A compelling 2-3 sentence description."
        }}
    }},
    "insights": {{
        "popular": {{
            "hook": "A captivating one-liner that makes you want to read this book",
            "why_match": "Why this matches what the user is looking for",
            "reading_mood": "Ideal reading mood or setting",
            "confidence": 0
        }},
        "deep": {{
            "hook": "A captivating one-liner",
            "why_match": "Why this matches",
            "reading_mood": "Ideal reading mood",
            "confidence": 0
        }},
        "character": {{
            "hook": "A captivating one-liner",
            "why_match": "Why this matches",
            "reading_mood": "Ideal reading mood",
            "confidence": 0
        }}
    }}
}}

Constraints:
- All 3 titles must be real, distinct, and non-empty.
- All 3 titles must be DIFFERENT from the source book: {title}.
- "popular": well-known, accessible title that closely matches the feeling.
- "deep": more literary or profound title aligned with the emotion.
- "character": title with a similar protagonist or character journey.
- {depth_instruction}
- Prioritize the provided web context for accuracy and relevance.
- The confidence field is an integer between 0 and 100.
- All descriptions must be enticing and give a taste of the story without spoilers.
- All text must be in English.
""".strip()


def _extract_title(value: Any) -> str | None:
    if isinstance(value, str):
        clean = value.strip()
        return clean or None
    if isinstance(value, dict):
        raw = value.get("title")
        if isinstance(raw, str):
            clean = raw.strip()
            return clean or None
    return None


def _normalize_payload(
    payload: dict[str, Any],
    source_title: str,
    fallback_titles: list[str] | None = None,
) -> dict[str, Any]:
    raw_books = payload.get("books") or payload.get("books_titles") or {}
    reply = payload.get("reply")

    if not isinstance(reply, str) or not reply.strip():
        reply = "Here are three personalized recommendations based on your preferences."

    result_titles: dict[str, str | None] = {"popular": None, "deep": None, "character": None}
    result_data: dict[str, dict | None] = {"popular": None, "deep": None, "character": None}
    seen: set[str] = set()

    for key in ("popular", "deep", "character"):
        entry = raw_books.get(key)
        author = None
        year = None
        description = None

        if isinstance(entry, dict):
            candidate = _extract_title(entry)
            author = str(entry.get("author", "")).strip() or None
            raw_year = entry.get("year")
            year = str(raw_year) if raw_year is not None else None
            description = str(entry.get("description", "")).strip() or None
        elif isinstance(entry, str):
            candidate = entry.strip() or None
        else:
            continue

        if not candidate:
            continue
        if _is_same_title(source_title, candidate):
            continue

        normalized = _normalize_title(candidate)
        if normalized in seen:
            continue

        seen.add(normalized)
        result_titles[key] = candidate
        result_data[key] = {
            "title": candidate,
            "author": author,
            "year": year,
            "description": description,
        }

    if fallback_titles:
        queue = [title for title in fallback_titles if title]
        for key in ("popular", "deep", "character"):
            if result_titles[key] is not None:
                continue
            for candidate in queue:
                if _is_same_title(source_title, candidate):
                    continue
                normalized = _normalize_title(candidate)
                if normalized in seen:
                    continue
                seen.add(normalized)
                result_titles[key] = candidate
                result_data[key] = {"title": candidate, "author": None, "year": None, "description": None}
                break

    raw_insights = payload.get("insights") if isinstance(payload.get("insights"), dict) else {}

    def _normalize_confidence(value: Any) -> int:
        if isinstance(value, bool):
            return 0
        if isinstance(value, (int, float)):
            return max(0, min(100, int(value)))
        return 72

    def _insight_for(key: str) -> dict[str, Any]:
        block = raw_insights.get(key) if isinstance(raw_insights.get(key), dict) else {}
        return {
            "hook": str(block.get("hook") or "A strong recommendation for your reading profile.").strip(),
            "why_match": str(block.get("why_match") or "This connects well with your expressed preferences.").strip(),
            "reading_mood": str(block.get("reading_mood") or "Perfect when you're in the mood for an engaging read.").strip(),
            "confidence": _normalize_confidence(block.get("confidence")),
        }

    return {
        "reply": reply.strip(),
        "books_titles": result_titles,
        "books_data": result_data,
        "insights": {
            "popular": _insight_for("popular"),
            "deep": _insight_for("deep"),
            "character": _insight_for("character"),
        },
    }


def _parse_json_or_raise(raw_text: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise LLMResponseError("LLM response is not valid JSON") from exc

    if not isinstance(parsed, dict):
        raise LLMResponseError("LLM response must be a JSON object")

    return parsed


async def _generate_with_openai(title: str, feeling: str, mode: str) -> dict[str, Any]:
    client = _create_openai_client()
    web_context = await _fetch_openlibrary_context(title)
    prompt = _build_prompt(title, feeling, mode)
    if web_context:
        prompt = (
            f"{prompt}\n\n"
            f"Contexte web (Open Library, utilise-le si pertinent):\n"
            f"{json.dumps(web_context, ensure_ascii=False)}"
        )

    try:
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.7,
            max_tokens=700,
        )
    except Exception as exc:
        raise ProviderUnavailableError("OpenAI provider call failed") from exc

    content = response.choices[0].message.content or "{}"
    parsed = _parse_json_or_raise(content)
    fallback_titles = [item.get("title", "") for item in web_context]
    return _normalize_payload(parsed, source_title=title, fallback_titles=fallback_titles)


async def _generate_with_gemini(title: str, feeling: str, mode: str) -> dict[str, Any]:
    if genai is None:
        raise ProviderUnavailableError("google-generativeai is not installed")

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise ProviderUnavailableError("GEMINI_API_KEY is missing")

    genai.configure(api_key=gemini_api_key)
    web_context = await _fetch_openlibrary_context(title)
    prompt = _build_prompt(title, feeling, mode)
    if web_context:
        prompt = (
            f"{prompt}\n\n"
            f"Contexte web (Open Library, utilise-le si pertinent):\n"
            f"{json.dumps(web_context, ensure_ascii=False)}"
        )

    if mode == "deep":
        model_candidates = [GEMINI_DEEP_MODEL, "gemini-2.5-pro", "gemini-1.5-pro"]
    else:
        model_candidates = [GEMINI_FLASH_MODEL, "gemini-2.5-flash", "gemini-1.5-flash"]

    last_exc = None
    for model_name in dict.fromkeys(model_candidates):
        model = genai.GenerativeModel(model_name)
        try:
            response = await asyncio.wait_for(
                model.generate_content_async(
                    prompt,
                    generation_config={
                        "response_mime_type": "application/json",
                        "temperature": 0.7,
                    },
                ),
                timeout=LLM_TIMEOUT_SECONDS,
            )
            text = (response.text or "").strip()
            parsed = _parse_json_or_raise(text)
            fallback_titles = [item.get("title", "") for item in web_context]
            return _normalize_payload(parsed, source_title=title, fallback_titles=fallback_titles)
        except LLMResponseError:
            raise
        except Exception as exc:
            last_exc = exc
            continue

    raise ProviderUnavailableError("Gemini provider call failed") from last_exc


async def generate_recommendation(
    title: str,
    feeling: str,
    mode: str = "flash",
    provider: str | None = None,
) -> dict[str, Any]:
    effective_provider = provider or DEFAULT_LLM_PROVIDER

    if effective_provider not in {"auto", "gemini", "openai"}:
        raise ValueError("Invalid provider. Use: auto, gemini, openai")

    if mode not in {"flash", "deep"}:
        raise ValueError("Invalid mode. Use: flash or deep")

    if effective_provider == "gemini":
        try:
            return await _generate_with_gemini(title, feeling, mode)
        except ProviderUnavailableError:
            return await _generate_with_openai(title, feeling, mode)

    if effective_provider == "openai":
        return await _generate_with_openai(title, feeling, mode)

    # Auto routing: prefer Gemini first (larger credit pool), then OpenAI fallback.
    try:
        return await _generate_with_gemini(title, feeling, mode)
    except ProviderUnavailableError:
        return await _generate_with_openai(title, feeling, mode)


def _ensure_base64_payload(image_base64: str) -> str:
    data = image_base64.split(",", 1)[1] if "," in image_base64 else image_base64
    try:
        base64.b64decode(data, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 image payload") from exc
    return data


async def _extract_title_with_gemini(image_base64: str, mime_type: str) -> str:
    if genai is None:
        raise ProviderUnavailableError("google-generativeai is not installed")

    gemini_api_key = os.getenv("GEMINI_API_KEY")
    if not gemini_api_key:
        raise ProviderUnavailableError("GEMINI_API_KEY is missing")

    genai.configure(api_key=gemini_api_key)
    image_data = _ensure_base64_payload(image_base64)

    prompt = (
        "Identifie le titre du livre visible sur cette couverture. "
        "Retourne UNIQUEMENT un JSON valide de la forme: "
        '{"title":"..."}. Si tu ne peux pas lire clairement, retourne {"title":""}.'
    )

    model = genai.GenerativeModel(GEMINI_FLASH_MODEL)
    try:
        response = await asyncio.wait_for(
            model.generate_content_async(
                [
                    {"mime_type": mime_type, "data": image_data},
                    prompt,
                ],
                generation_config={"response_mime_type": "application/json", "temperature": 0.2},
            ),
            timeout=LLM_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        raise ProviderUnavailableError("Gemini image analysis failed") from exc

    payload = _parse_json_or_raise((response.text or "{}").strip())
    title = payload.get("title")
    if not isinstance(title, str):
        return ""
    return title.strip()


async def _extract_title_with_openai(image_base64: str, mime_type: str) -> str:
    client = _create_openai_client()
    image_data = _ensure_base64_payload(image_base64)
    image_url = f"data:{mime_type};base64,{image_data}"

    prompt = (
        "Identify the book title shown on this cover. Return JSON only: "
        '{"title":"..."}. If unreadable, return {"title":""}.'
    )

    try:
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": image_url}},
                    ],
                }
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=200,
        )
    except Exception as exc:
        raise ProviderUnavailableError("OpenAI image analysis failed") from exc

    payload = _parse_json_or_raise((response.choices[0].message.content or "{}").strip())
    title = payload.get("title")
    if not isinstance(title, str):
        return ""
    return title.strip()


async def extract_title_from_image(
    image_base64: str,
    mime_type: str,
    provider: str | None = None,
) -> str:
    effective_provider = provider or DEFAULT_LLM_PROVIDER
    if effective_provider not in {"auto", "gemini", "openai"}:
        raise ValueError("Invalid provider. Use: auto, gemini, openai")

    if effective_provider == "gemini":
        try:
            return await _extract_title_with_gemini(image_base64, mime_type)
        except ProviderUnavailableError:
            return await _extract_title_with_openai(image_base64, mime_type)

    if effective_provider == "openai":
        return await _extract_title_with_openai(image_base64, mime_type)

    try:
        return await _extract_title_with_gemini(image_base64, mime_type)
    except ProviderUnavailableError:
        return await _extract_title_with_openai(image_base64, mime_type)
