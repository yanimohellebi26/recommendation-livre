import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from services.gpt import (
    LLMResponseError,
    ProviderUnavailableError,
    extract_title_from_image,
    generate_recommendation,
)
from services.openlibrary import get_book_info
from services.rate_limit import RateLimiter, client_key, env_int

logger = logging.getLogger(__name__)

CATEGORIES = ("popular", "deep", "character")

# Each recommendation triggers a paid LLM call: cap requests per client (0 disables).
recommendation_limiter = RateLimiter(max_requests=env_int("RATE_LIMIT_PER_MINUTE", 10), window_seconds=60)
# ... and across all clients over 24 hours, so many addresses together cannot run up the bill.
daily_limiter = RateLimiter(max_requests=env_int("DAILY_LIMIT", 200), window_seconds=24 * 3600)


async def enforce_rate_limit(request: Request) -> None:
    key = client_key(request.headers, request.client.host if request.client else None)
    retry_after = recommendation_limiter.hit(key)
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a moment and try again.",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )


def spend_daily_budget() -> None:
    """Count one valid request against the shared daily cap; called just before the LLM."""
    retry_after = daily_limiter.hit("all")
    if retry_after is not None:
        raise HTTPException(
            status_code=429,
            detail="This free demo has reached its daily limit of recommendations. Please come back tomorrow.",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )


router = APIRouter(dependencies=[Depends(enforce_rate_limit)])


class RecommendationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    feeling: str = Field(..., min_length=1, max_length=500)
    mode: Literal["flash", "deep"] = "flash"
    provider: Literal["auto", "gemini", "openai"] = "auto"


class ImageRecommendationRequest(BaseModel):
    image_base64: str = Field(..., min_length=30)
    mime_type: Literal["image/jpeg", "image/png", "image/webp"] = "image/jpeg"
    feeling: str = Field(..., min_length=1, max_length=500)
    mode: Literal["flash", "deep"] = "flash"
    provider: Literal["auto", "gemini", "openai"] = "auto"


async def _build_books_payload(recommendation_result: dict) -> dict:
    """Add Open Library's cover and metadata to each pick.

    ``verified`` tells the reader whether Open Library knows the book: when it does not
    (or cannot be reached), everything on the card comes from the model.
    """
    llm_books = recommendation_result["books_data"]

    # Fetch all 3 Open Library lookups in parallel; the LLM's author disambiguates the title.
    async def _lookup(cat: str):
        book = llm_books.get(cat)
        return await get_book_info(book["title"], book.get("author"), book.get("year")) if book else None

    ol_results = await asyncio.gather(
        *[_lookup(cat) for cat in CATEGORIES],
        return_exceptions=True,
    )

    books_data = {}
    for i, category in enumerate(CATEGORIES):
        result = ol_results[i]
        llm_book = llm_books.get(category) or {}

        if isinstance(result, Exception):
            logger.warning("Open Library lookup failed for %s: %s", category, result)
            ol_info = None
        else:
            ol_info = result

        if ol_info:
            if ol_info.get("description") in (None, "", "No description available."):
                ol_info["description"] = llm_book.get("description") or ol_info.get("description")
            if ol_info.get("author") in (None, "", "Unknown author"):
                ol_info["author"] = llm_book.get("author") or ol_info.get("author")
            books_data[category] = {**ol_info, "verified": True}
        elif llm_book and llm_book.get("title"):
            books_data[category] = {
                "title": llm_book.get("title", "Unknown"),
                "author": llm_book.get("author") or "Unknown author",
                "year": llm_book.get("year") or "Unknown year",
                "description": llm_book.get("description") or "No description available.",
                "cover_url": None,
                "verified": False,
            }
        else:
            books_data[category] = None
    return books_data


@router.post("/")
async def chatbot_endpoint(body: RecommendationRequest):
    spend_daily_budget()
    try:
        recommendation_result = await generate_recommendation(
            body.title,
            body.feeling,
            body.mode,
            body.provider,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ProviderUnavailableError as exc:
        logger.warning("LLM provider unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Recommendation service unavailable",
        ) from exc
    except LLMResponseError as exc:
        logger.error("Invalid LLM response: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Invalid recommendation response from provider",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected recommendation failure")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

    books_data = await _build_books_payload(recommendation_result)

    return {
        "reply": recommendation_result["reply"],
        "books": books_data,
        "insights": recommendation_result["insights"],
        "model": recommendation_result["model"],
    }


@router.post("/from-image")
async def chatbot_from_image(body: ImageRecommendationRequest):
    spend_daily_budget()
    try:
        title = await extract_title_from_image(
            image_base64=body.image_base64,
            mime_type=body.mime_type,
            provider=body.provider,
        )
        if not title:
            raise HTTPException(
                status_code=422,
                detail="Could not clearly identify the book title from the image.",
            )

        recommendation_result = await generate_recommendation(
            title,
            body.feeling,
            body.mode,
            body.provider,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ProviderUnavailableError as exc:
        logger.warning("LLM provider unavailable (image flow): %s", exc)
        raise HTTPException(status_code=503, detail="Recommendation service unavailable") from exc
    except LLMResponseError as exc:
        logger.error("Invalid LLM response (image flow): %s", exc)
        raise HTTPException(status_code=502, detail="Invalid recommendation response from provider") from exc
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected image recommendation failure")
        raise HTTPException(status_code=500, detail="Internal server error") from exc

    books_data = await _build_books_payload(recommendation_result)

    return {
        "detected_title": title,
        "reply": recommendation_result["reply"],
        "books": books_data,
        "insights": recommendation_result["insights"],
        "model": recommendation_result["model"],
    }
