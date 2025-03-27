import httpx

async def get_book_info(title: str) -> dict:
    """
    Recherche un livre sur Open Library par titre.
    Retourne les métadonnées utiles : titre, auteur, année, description, sujets, image de couverture.
    """
    print(f"🔎 Recherche Open Library pour : {title}")

    base_url = "https://openlibrary.org"
    search_url = f"{base_url}/search.json?title={title}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            # 🔍 Étape 1 — Requête de recherche par titre
            response = await client.get(search_url)
            if response.status_code != 200:
                print(f"❌ Échec de la recherche : {response.status_code}")
                return None

            data = response.json()
            if not data.get("docs"):
                print("❌ Aucun résultat trouvé.")
                return None

            # 🥇 Prendre le premier résultat
            first = data["docs"][0]
            work_key = first.get("key")  # ex: /works/OL12345W
            cover_id = first.get("cover_i")
            real_title = first.get("title", "Titre inconnu")
            author = first.get("author_name", ["Auteur inconnu"])[0]
            year = first.get("first_publish_year", "Année inconnue")

            # 🖼️ URL de la couverture
            cover_url = f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None

            # 🔎 Étape 2 — Détails complets avec le work_key
            description = None
            subjects = []

            if work_key:
                detail_url = f"{base_url}{work_key}.json"
                detail_response = await client.get(detail_url)

                if detail_response.status_code == 200:
                    detail_data = detail_response.json()

                    # 📝 Description
                    desc_data = detail_data.get("description")
                    if isinstance(desc_data, dict):
                        description = desc_data.get("value", "").strip()
                    elif isinstance(desc_data, str):
                        description = desc_data.strip()

                    # 🏷️ Sujets
                    subjects = detail_data.get("subjects", [])
                    if not isinstance(subjects, list):
                        subjects = []

            print(f"✅ Livre trouvé : {real_title} ({author}, {year})")
            return {
                "title": real_title,
                "author": author,
                "year": year,
                "description": description,
                "subjects": subjects,
                "cover_url": cover_url
            }

        except Exception as e:
            print(f"❌ Exception lors de l'appel Open Library : {e}")
            return None
