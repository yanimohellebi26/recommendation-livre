import httpx
from urllib.parse import quote

async def get_book_info(title: str) -> dict:
    """
    Recherche un livre sur Open Library par titre.
    Retourne les métadonnées utiles : titre, auteur, année, description, image.
    """
    print(f"🔎 Recherche Open Library pour : {title}")

    base_url = "https://openlibrary.org"
    search_url = f"{base_url}/search.json?title={quote(title)}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.get(search_url)
            if response.status_code != 200:
                print(f"❌ Erreur HTTP : {response.status_code}")
                return None

            data = response.json()
            docs = data.get("docs", [])
            if not docs:
                print("❌ Aucun résultat trouvé.")
                return None

            first = docs[0]
            work_key = first.get("key")
            real_title = first.get("title", "Titre inconnu")
            author = first.get("author_name", ["Auteur inconnu"])[0]
            year = first.get("first_publish_year", "Année inconnue")
            cover_id = first.get("cover_i")
            cover_url = f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None

            # 🧠 Détails supplémentaires via le work_key
            description = None
            if work_key:
                detail_url = f"{base_url}{work_key}.json"
                detail_response = await client.get(detail_url)

                if detail_response.status_code == 200:
                    detail_data = detail_response.json()

                    desc = detail_data.get("description")
                    if isinstance(desc, dict):
                        description = desc.get("value", "").strip()
                    elif isinstance(desc, str):
                        description = desc.strip()

            print(f"✅ Livre : {real_title} ({author}, {year})")
            return {
                "title": real_title,
                "author": author,
                "year": year,
                "description": description or "Pas de description disponible.",
                "cover_url": cover_url
            }

        except Exception as e:
            print(f"❌ Exception : {e}")
            return None
