from fastapi import APIRouter, Request
from services.openlibrary import get_book_info
from services.gpt import generate_recommendation

router = APIRouter()


@router.post("/")
async def chatbot_endpoint(request: Request):
    data = await request.json()
    title = data.get("title")
    feeling = data.get("feeling")

    # 🧠 Génération de recommandations avec GPT
    recommendation_result = generate_recommendation(title, feeling)

    # 📖 Récupération précise des titres suggérés
    suggested_titles = recommendation_result["books_titles"]

    # 📚 Obtention des informations détaillées depuis OpenLibrary
    books_data = {}
    for category in ["popular", "deep", "character"]:
        book_title = suggested_titles.get(category)
        books_data[category] = await get_book_info(book_title) if book_title else None

    return {
        "reply": recommendation_result["reply"],
        "books": books_data
    }
