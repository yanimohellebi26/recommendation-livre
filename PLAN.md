# Revue complète & Plan d'amélioration — BookBot

> Générée le 15 mars 2026

---

## 1. État actuel du projet

### Stack

| Couche | Techno |
|---|---|
| Backend | Python 3 · FastAPI · Uvicorn |
| IA | GPT-3.5-turbo → **migrer vers GPT-4o-mini / Gemini 2.5** |
| Métadonnées livres | Open Library API (gratuit, sans clé) |
| Frontend | React 19 · Vite 6 · Axios |
| Déploiement | Vercel (FE) · Render (BE) |
| Base de données | **Aucune** — 100 % stateless |

### Architecture

```
User → (1) titre du livre → (2) ressenti
         ↓
     POST /chatbot/ { title, feeling }
         ↓
     gpt.py → GPT → texte libre → regex extraction des titres
         ↓
     openlibrary.py → métadonnées pour chaque titre
         ↓
     { reply, books: { popular, deep, character } }
         ↓
     Frontend → bulles de chat + 3 BookCard
```

---

## 2. Bugs critiques (corrigés dans ce commit)

| # | Fichier | Problème | Correction |
|---|---|---|---|
| 1 | `requirements.txt` | Package `dotenv` invalide ; `httpx` en double | Supprimés |
| 2 | `services/gpt.py` | `extract_unique_titles` cherche des `"guillemets"` mais le prompt retourne `📖 Titre : …` → les 3 titres sont `None` | Regex corrigé : `r'📖 Titre\s*:\s*(.+)'` |
| 3 | `services/openlibrary.py` | Titre non URL-encodé → requêtes cassées pour titres avec espaces/accents | `urllib.parse.quote(title)` |
| 4 | `routes/chatbot.py` | Aucune validation → `None` injecté dans le prompt GPT | Modèle Pydantic `RecommendationRequest` |
| 5 | `services/gpt.py` | Appel OpenAI **synchrone** dans un handler `async` FastAPI → bloque l'event loop | Migration vers `AsyncOpenAI` + `await` |

### Problèmes secondaires (corrigés)

- URL backend hardcodée dans `App.jsx` → `import.meta.env.VITE_API_URL`
- Pas de spinner ni désactivation pendant le chargement
- Pas de bouton "Recommencer"
- `index.html` : titre "Vite + React", `lang="en"` alors que l'app est en français
- Pas de `.env.example` → ajouté pour backend et frontend

---

## 3. Plan UI/UX — "BookShelf Experience"

### Phase 1 — Corrections fondamentales ✅ (fait)

- [x] Changer `<title>` HTML → `"BookBot – Recommandations personnalisées"`
- [x] Ajouter `lang="fr"` sur `<html>`
- [x] Remplacer l'URL hardcodée par `import.meta.env.VITE_API_URL`
- [x] Bouton **"Recommencer"** après les résultats
- [x] Désactiver input + bouton pendant le chargement (prevent double-submit)
- [x] Indicateur de chargement dans le chat

### Phase 2 — Interface "librairie" (1 semaine)

**Design system**
- Palette : fond crème `#FAF7F2`, typographie serif (`Playfair Display` + `Inter`)
- Thème sombre optionnel (toggle 🌙/☀️)
- CSS Modules ou Tailwind CSS (remplacer tous les `style={{...}}` inline)

**Header / Hero**
```
┌──────────────────────────────────────┐
│  📚 BookBot          [Historique] 🌙 │
│  "Votre libraire personnel IA"       │
└──────────────────────────────────────┘
```

**Zone de chat repensée**
- Bulles avec avatar (🤖 / 👤), timestamps
- Animation d'entrée (slide-in depuis le bas)
- Input avec placeholder dynamique, compteur de caractères

**Cartes livres (`BookCard`)**
- Grille 3 colonnes responsive
- Badge coloré par catégorie : `Populaire` (bleu) · `Profond` (violet) · `Personnages` (orange)
- Étoiles de notation (local state)
- Lien "Voir sur Open Library"
- Skeleton loader pendant le fetch

### Phase 3 — Fonctionnalités UX avancées (2 semaines)

| Fonctionnalité | Valeur ajoutée |
|---|---|
| **Historique local** (localStorage) | L'utilisateur retrouve ses conversations |
| **Bibliothèque personnelle** | Bouton "Ajouter à ma liste" → page `/ma-liste` |
| **Partage** | URL courte ou screenshot des recommandations |
| **Autocomplétion** | Open Library suggest API pendant la saisie |
| **Responsive mobile** | Layout adaptatif (actuellement absent) |
| **Onboarding** | 3 slides d'intro pour les nouveaux visiteurs |

---

## 4. Plan Backend — Migration vers modèles IA puissants

### Choix du modèle

Vous avez **300 € de crédits Gemini** vs **6 € OpenAI**. Recommandation :

| Modèle | Qualité | Coût / 1M tokens | Usage recommandé |
|---|---|---|---|
| GPT-3.5-turbo (actuel) | ★★☆ | ~0,50 $ | À remplacer |
| **GPT-4o-mini** ✅ (court terme) | ★★★ | ~0,15 $ in / 0,60 $ out | Fallback OpenAI (6 €) |
| **Gemini 2.5 Flash** (prioritaire) | ★★★★ | ~0,10 $ in / 0,40 $ out | Route principale (300 €) |
| **Gemini 2.5 Pro** | ★★★★★ | ~1,25 $ in / 10 $ out | Mode "analyse approfondie" |

**Stratégie** :
- Route principale → `gemini-2.5-flash`
- Mode profond (bouton) → `gemini-2.5-pro`
- Fallback → `gpt-4o-mini` si quota Gemini épuisé

### Phase 1 — Migration Gemini + JSON structuré (2–3 jours)

**Nouveau `services/gemini.py`**
```python
import google.generativeai as genai
import os, json

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

async def generate_recommendation(title: str, feeling: str, mode: str = "flash") -> dict:
    model_name = "gemini-2.5-pro" if mode == "deep" else "gemini-2.5-flash"
    model = genai.GenerativeModel(
        model_name,
        generation_config={"response_mime_type": "application/json"}  # JSON garanti
    )
    response = await model.generate_content_async(prompt)
    return json.loads(response.text)
```

**Schéma de sortie forcé** (plus de regex !)
```json
{
  "reply": "string",
  "books": {
    "popular":   { "title": "string", "reason": "string" },
    "deep":      { "title": "string", "reason": "string" },
    "character": { "title": "string", "reason": "string" }
  }
}
```

**Nouveau modèle Pydantic**
```python
class RecommendationRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    feeling: str = Field(..., min_length=1, max_length=500)
    mode: Literal["flash", "deep"] = "flash"
```

### Phase 2 — Endpoints enrichis (1 semaine)

| Endpoint | Modèle | Description |
|---|---|---|
| `POST /chatbot/` | Gemini 2.5 Flash | Recommandation de base |
| `POST /chatbot/?mode=deep` | Gemini 2.5 Pro | Analyse approfondie |
| `GET /books/{title}/summary` | Gemini 2.5 Flash | Résumé à la demande |
| `POST /books/compare` | Gemini 2.5 Pro | Comparaison de deux livres |
| `POST /books/ask` | Gemini 2.5 Flash | Question libre sur un livre |

### Phase 3 — Persistance & personnalisation (2 semaines)

**Schéma DB (SQLite → PostgreSQL)**
```
User → Sessions → Recommendations → Books (cache Open Library)
                                   ↑
                              Ratings (étoiles 1–5)
```

**Endpoints à créer**
```
POST  /auth/session      → session anonyme (cookie)
GET   /history           → historique des recommandations
POST  /library           → sauvegarder un livre
GET   /library           → liste des livres sauvegardés
POST  /books/{id}/rate   → noter 1–5 étoiles
```

**Améliorations prompt**
- Cache Open Library en DB (évite les re-fetch)
- Injecter l'historique des livres déjà recommandés pour éviter les doublons

### Phase 4 — Observabilité & qualité (en continu)

- [ ] Logs structurés (`loguru`)
- [ ] Rate limiting (`slowapi` — 10 req/min par IP)
- [ ] Endpoint `GET /health` (statut IA + Open Library)
- [ ] Tests backend `pytest` + `pytest-asyncio` (coverage ≥ 80 %)
- [ ] Tests frontend `Vitest` + `React Testing Library`

---

## 5. Résumé des priorités

| Priorité | Action | Durée |
|---|---|---|
| 🔴 Urgent | 5 bugs critiques corrigés ✅ | Fait |
| 🟠 Court terme | Migrer vers Gemini 2.5 Flash (JSON structuré) | Jours 2–3 |
| 🟡 Moyen terme | Refonte UI (CSS, cartes, reset, spinner) | Semaine 1 |
| 🟢 Long terme | DB + historique + fonctionnalités avancées | Semaines 2–4 |

---

## 6. Variables d'environnement requises

### Backend (`backend/.env`)
```
OPENAI_API_KEY=sk-...          # Clé OpenAI (6 € de crédit)
GEMINI_API_KEY=AIza...         # Clé Google Gemini (300 € de crédit) — migration Phase 1
```

### Frontend (`frontend/.env`)
```
VITE_API_URL=https://recommendation-livre.onrender.com   # URL de l'API backend
```
