from fastapi import APIRouter, Request
from services.openlibrary import get_book_info
from services.gpt import generate_recommendation

router = APIRouter()

@router.post("/")
async def chatbot_endpoint(request: Request):
    data = await request.json()
    title = data.get("title")
    feeling = data.get("feeling")

    book_info = await get_book_info(title)
    recommendation = await generate_recommendation(title, feeling, book_info)

    return {
        "reply": recommendation,
        "book": {
            "title": book_info.get("title"),
            "author": book_info.get("author"),
            "description": book_info.get("description"),
            "cover_url": book_info.get("cover_url")
        }
    }
