from fastapi import APIRouter, Request
from services.openlibrary import get_book_info
from services.gpt import generate_recommendation
import re

router = APIRouter()

# 🔍 Fonction pour extraire tous les titres entre guillemets dans le texte GPT
def extract_unique_titles(text: str) -> list:
    titles = re.findall(r'\"([^\"]+)\"', text)
    seen = set()
    return [t for t in titles if not (t in seen or seen.add(t))][:3]

@router.post("/")
async def chatbot_endpoint(request: Request):
    data = await request.json()
    title = data.get("title")
    feeling = data.get("feeling")

    # 🧠 Génère les recommandations textuelles via GPT
    recommendation_result = generate_recommendation(title, feeling)

    # 🔍 Récupère les titres des suggestions
    titles = recommendation_result["books_titles"]

    # 📚 Récupère les informations des livres via OpenLibrary
    books_data = {
        "popular": await get_book_info(titles["popular"]) if titles["popular"] else None,
        "deep": await get_book_info(titles["deep"]) if titles["deep"] else None,
        "character": await get_book_info(titles["character"]) if titles["character"] else None
    }

    return {
        "reply": recommendation_result["reply"],
        "books": books_data
    }
