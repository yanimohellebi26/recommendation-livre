# BookBot

[![CI](https://github.com/yanimohellebi26/recommendation-livre/actions/workflows/ci.yml/badge.svg)](https://github.com/yanimohellebi26/recommendation-livre/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![React 19](https://img.shields.io/badge/React-19-61DAFB)

**A conversational book recommender that matches how a book made you feel, not just its genre.**
Name a book that stayed with you, say what moved you about it, and BookBot answers with three
real books seen from three angles: a popular pick, a deeper literary pick, and one whose
main character mirrors the one you loved. Each comes with its cover and metadata from
Open Library and a short explanation of why it matches.

**Live demo:** <https://recommendation-livre.vercel.app>. Nothing to install. The API runs
on a free tier that sleeps when idle, so the first request after a pause can take up to a
minute; the page starts waking it up as soon as it loads.

![BookBot: a two-step conversation followed by three recommendation cards](docs/screenshot.webp)

<sub>Real output of the live demo (December 2026) for *The Night Circus* and "the dreamy,
magical atmosphere and the slow-burning romance". Covers, authors, years and descriptions
come from Open Library; the reply, the hooks and the match explanations are written by the
model.</sub>

## How it works

```mermaid
flowchart LR
    U([Reader]) -->|title + feeling| FE["React app<br/>Vercel"]
    FE -->|POST /chatbot/| API["FastAPI<br/>Render"]
    API -->|"① search the source title"| OL1[("Open Library")]
    API -->|"② prompt + reference metadata, JSON output"| LLM{{"Gemini 2.5 Flash / Pro<br/>fallback: OpenAI gpt-4o-mini"}}
    LLM --> N["③ normalise<br/>drop the source book and duplicates<br/>fill gaps"]
    N -->|"④ three lookups in parallel"| OL2[("Open Library<br/>covers, metadata")]
    OL2 -->|reply + 3 books + insights| FE
```

1. **Grounding.** The backend searches Open Library for the book the reader named and passes
   up to ten matching records (title, author, year, subjects) to the model as reference
   metadata, so it can check titles and authors instead of recalling them.
2. **Structured generation.** The model must answer in JSON (`response_mime_type` for Gemini,
   `json_object` for OpenAI) following a fixed schema: a short reply, one book per category
   (`popular`, `deep`, `character`) and, for each, a hook, why it matches, a reading mood and a
   confidence score. *Quick* mode uses Gemini 2.5 Flash, *Deep* mode Gemini 2.5 Pro with a
   prompt asking for a four-axis analysis (themes, style, character arc, emotional impact).
3. **Normalisation in code.** The answer is cleaned before it reaches the UI: the source book
   and its editions are removed (accent- and case-insensitive title comparison), duplicates
   across categories are dropped, empty slots are filled from the Open Library results, and
   malformed fields get safe defaults.
4. **Enrichment.** The three picks are looked up on Open Library in parallel, by title and by
   the author the model gave, for the cover, author, first publication year and description.
   Among exact title matches, the record with a cover and the most editions wins, so a
   graphic novel or a study guide does not stand in for the book itself. If a lookup fails or
   only finds books by other authors, the card falls back to the model's metadata, without a
   cover.

Other choices worth noting:

- **Provider fallback.** Gemini is tried first; if it is unavailable (missing key, quota,
  timeout) the request goes to OpenAI. OpenAI can also be chosen directly from the settings
  menu.
- **Prompt-injection hygiene.** User input is wrapped in tags and the system prompt tells the
  model to ignore instructions found inside it; inputs are length-limited by Pydantic.
- **Public-demo protection.** Every recommendation is a paid LLM call, so the recommendation
  routes are limited to 10 requests per minute per client and 200 per 24 hours for all
  clients together (HTTP 429 beyond). The client is identified by the address header its
  host guarantees (`CF-Connecting-IP` on Render, `X-Real-IP` on Vercel), never by
  `X-Forwarded-For`, which a caller can forge. Both counters are per instance.
- **Cover-photo entry point.** `POST /chatbot/from-image` reads the title from a photo of a
  cover (Gemini or OpenAI vision) and then runs the same pipeline. The current UI does not
  expose it yet.

## API

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/health` | — | `{"status": "ok", "providers": {"gemini": bool, "openai": bool}}` (configured or not, keys never exposed) |
| `POST` | `/chatbot/` | `{"title", "feeling", "mode": "flash"\|"deep", "provider": "gemini"\|"auto"\|"openai"}` | `{"reply", "books": {popular, deep, character}, "insights": {...}}` |
| `POST` | `/chatbot/from-image` | `{"image_base64", "mime_type", "feeling", "mode", "provider"}` | same as above plus `detected_title` |

Errors: `400` invalid image payload, `422` invalid input or unreadable cover, `429` too many requests, `502` the model returned invalid JSON,
`503` no LLM provider available.

## Run it locally

Requirements: Python 3.10+, Node 18+ (CI uses 22), and a Gemini or OpenAI API key.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set GEMINI_API_KEY and/or OPENAI_API_KEY
uvicorn main:app --reload --port 8000
```

```bash
# Frontend (in another terminal)
cd frontend
npm ci
npm run dev                 # http://localhost:5173
```

In development the frontend calls `http://127.0.0.1:8000` unless `VITE_API_URL` is set.
Without any API key the backend still starts, but `/chatbot/` answers `503`.

### Configuration (`backend/.env`)

| Variable | Default | Role |
|---|---|---|
| `GEMINI_API_KEY` | — | Gemini key (primary provider) |
| `OPENAI_API_KEY` | — | OpenAI key (fallback provider) |
| `GEMINI_FLASH_MODEL` / `GEMINI_DEEP_MODEL` | `gemini-2.5-flash` / `gemini-2.5-pro` | models for *Quick* and *Deep* modes |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model |
| `DEFAULT_LLM_PROVIDER` | `gemini` | provider used when the request does not specify one |
| `LLM_TIMEOUT_SECONDS` | `30` | timeout of each LLM call |
| `RATE_LIMIT_PER_MINUTE` | `10` | recommendation requests per client per minute, `0` disables |
| `DAILY_LIMIT` | `200` | recommendation requests per 24 hours for all clients together, **per instance**, `0` disables |
| `TRUSTED_IP_HEADER` | detected on Render and Vercel | header holding the caller's address on another host; without it, the socket address is used |

The frontend reads `VITE_API_URL` and `VITE_DEFAULT_PROVIDER` (see `frontend/.env.example`).

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest                      # offline: the LLM and Open Library are stubbed
ruff check .

cd ../frontend
npm run lint && npm run build
```

The backend tests cover the recommendation core (normalisation, provider fallback, JSON
validation), the Open Library client (against an in-memory HTTP transport), the rate limiter
and the HTTP layer (validation, error codes, 429). GitHub Actions runs all of the above on
pushes to `main` and on pull requests.

## Project structure

```
backend/
  main.py                  FastAPI app, CORS, /health
  routes/chatbot.py        recommendation routes, Open Library enrichment, rate limit
  services/gpt.py          prompts, Gemini/OpenAI calls, JSON normalisation
  services/openlibrary.py  Open Library search + work details, with retries
  services/rate_limit.py   in-memory sliding-window limiter
  tests/                   pytest suite
frontend/
  src/App.jsx              conversation flow (title -> feeling -> results)
  src/components/BookCard.jsx
```

## Limitations

- Recommendations come from a language model. The prompt forbids invented titles and Open
  Library is used to check them, but a pick can still be a loose match.
- Years come from Open Library's record and can be wrong, especially for translations that
  Open Library files under their original title (in the screenshot above, the year shown for
  *The Nightingale* is Open Library's, not the 2015 novel's).
- The "% match" is the model's own estimate, not a measured accuracy.
- The rate limits, including the daily cap, live in process memory: they reset on restart and
  each instance counts its own requests, so the real ceiling is the cap times the number of
  instances. A hard spending limit has to be set with the LLM provider.
- No accounts or history: each search is independent. The product roadmap (in French) is in
  [`PLAN.md`](PLAN.md).

## License

[MIT](LICENSE)
