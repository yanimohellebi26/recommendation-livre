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
    recommendation_text = generate_recommendation(title, feeling)

    # 🔍 Extrait les titres des 3 suggestions
    titles = extract_unique_titles(recommendation_text)  # Corrected function name
    popular = await get_book_info(titles[0]) if len(titles) > 0 else None
    deep = await get_book_info(titles[1]) if len(titles) > 1 else None
    character = await get_book_info(titles[2]) if len(titles) > 2 else None

    return {
        "reply": recommendation_text,
        "books": {
            "popular": popular,
            "deep": deep,
            "character": character
        }
    }
