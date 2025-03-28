from openai import OpenAI
import os
import re

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def extract_unique_titles(text: str) -> list:
    """Extract up to 3 unique book titles enclosed in quotes."""
    titles = re.findall(r'\"([^\"]+)\"', text)
    unique_titles = []
    seen = set()
    for title in titles:
        if title not in seen:
            unique_titles.append(title)
            seen.add(title)
        if len(unique_titles) == 3:
            break
    return unique_titles


def generate_recommendation(title: str, feeling: str) -> dict:
    prompt = f"""
L'utilisateur a adoré le livre « {title} ».
Il a précisé ce qu’il a le plus aimé : {feeling}.

Tu es un expert littéraire très pointu. Tu dois proposer **trois suggestions de livres** parfaitement argumentées et différenciées. Chaque suggestion doit être cohérente avec le ressenti de l'utilisateur et bien ancrée dans une logique de recommandation littéraire.

Voici les trois angles attendus :

1. 🔥 **Suggestion populaire proche** :
   - Livre très connu ou grand public avec points communs narratifs, thématiques ou stylistiques avec {title}.
   - Explique clairement la similarité (univers, rivalité, ton, structure, etc.).

2. 🧠 **Suggestion profonde par thèmes et ressentis** :
   - Livre plus subtil ou moins connu abordant profondément les thèmes émotionnels exprimés ({feeling}).
   - Explique comment l'auteur traite ces sujets de manière approfondie et littéraire.

3. 💫 **Suggestion basée sur le personnage** :
   - Livre avec un personnage principal similaire au héros de {title} (complexité, charisme, impact).
   - Explique l’influence comparable sur le lecteur.

Utilise le format clair suivant :

🔥 Suggestion populaire :
📖 Titre : ...
✍️ Auteur : ...
💬 Pourquoi : ...

🧠 Suggestion profonde :
📖 Titre : ...
✍️ Auteur : ...
💬 Pourquoi : ...

💫 Suggestion par personnage :
📖 Titre : ...
✍️ Auteur : ...
💬 Pourquoi : ...
"""

    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.9,
        max_tokens=800
    )

    recommendation_text = response.choices[0].message.content.strip()
    titles = extract_unique_titles(recommendation_text)

    return {
        "reply": recommendation_text,
        "books_titles": {
            "popular": titles[0] if len(titles) > 0 else None,
            "deep": titles[1] if len(titles) > 1 else None,
            "character": titles[2] if len(titles) > 2 else None
        }
    }
