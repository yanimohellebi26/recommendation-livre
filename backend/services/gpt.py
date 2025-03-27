import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

async def generate_recommendation(title: str, feeling: str, book_info: dict) -> str:
    description = book_info.get("description", "")
    subjects = book_info.get("subjects", [])
    subjects_text = ", ".join(subjects[:5])  # max 5 sujets

    prompt = f"""
Tu es un assistant littéraire.

L'utilisateur a aimé le livre "{title}".
Il a aimé particulièrement : "{feeling}"

Description du livre :
{description if description else "Non disponible"}

Thèmes principaux : {subjects_text if subjects_text else "Non disponibles"}

Peux-tu recommander un autre livre qui aurait une ambiance ou un message similaire ?
Réponds sous cette forme :
📖 Titre : ...
✍️ Auteur : ...
💬 Pourquoi cette recommandation : ...
"""

    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{
                "role": "user",
                "content": prompt
            }],
            temperature=0.7,
            max_tokens=300
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        print("❌ Erreur GPT :", e)
        return f"Erreur lors de la génération de la réponse : {str(e)}"
