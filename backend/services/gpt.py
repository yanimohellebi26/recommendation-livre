from openai import OpenAI
import os
import re

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def extract_unique_titles(text: str) -> list:
    """Extract up to 3 unique book titles enclosed in quotes."""
    titles = re.findall(r'\"([^\"]+)\"', text)
    seen = set()
    return [t for t in titles if not (t in seen or seen.add(t))][:3]

def generate_recommendation(title: str, feeling: str) -> dict:
    prompt = f"""
L'utilisateur a adoré le livre « {title} ».
Il a précisé ce qu’il a le plus aimé : {feeling}.

Tu es un expert littéraire très pointu. Tu dois proposer **trois suggestions de livres** parfaitement argumentées et différenciées. Chaque suggestion doit être cohérente avec le ressenti de l'utilisateur et bien ancrée dans une logique de recommandation littéraire.

Voici les trois angles attendus :

1. 🔥 **Suggestion populaire proche** :
   - Recommande un livre **très connu ou grand public** qui partage des **points communs narratifs, thématiques ou stylistiques** avec {title}.
   - Appuie ta suggestion sur des éléments clés partagés : univers magique, rivalité, ton, structure de l’histoire, etc.
   - Sois clair sur **ce qui rend les deux livres proches** dans leur impact ou leur accessibilité.

2. 🧠 **Suggestion profonde par thèmes et ressentis** :
   - Propose un livre **plus subtil ou moins connu**, mais qui aborde avec finesse les **thèmes émotionnels** exprimés par l'utilisateur (comme {feeling}).
   - Montre comment le nouveau livre aborde des concepts similaires (ex : solitude, quête de sens, loyauté, rédemption) à travers une approche littéraire riche.
   - Idéalement, cite un auteur qui traite ces sujets avec profondeur.

3. 💫 **Suggestion basée sur le personnage** :
   - Analyse le héros de {title} et déduis **son influence dans le ressenti du lecteur** : est-il un guide, un révélateur de valeurs, un anti-héros attachant ?
   - Recommande un livre dont le personnage principal évoque un **mélange similaire de complexité, de charisme et d'impact narratif**.
   - Mentionne aussi comment ce personnage agit sur le lecteur de façon comparable.

Réponds dans ce format clair et organisé :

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

    recommendation_text = response.choices[0].message.content
    titles = extract_unique_titles(recommendation_text)

    return {
        "reply": recommendation_text,
        "books_titles": {
            "popular": titles[0] if len(titles) > 0 else None,
            "deep": titles[1] if len(titles) > 1 else None,
            "character": titles[2] if len(titles) > 2 else None
        }
    }