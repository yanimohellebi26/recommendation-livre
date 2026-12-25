# BookBot

[![CI](https://github.com/yanimohellebi26/recommendation-livre/actions/workflows/ci.yml/badge.svg)](https://github.com/yanimohellebi26/recommendation-livre/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-009688)
![React 19](https://img.shields.io/badge/React-19-61DAFB)

**A book recommender that starts from how a book made you feel, not just its genre.**
Finish one sentence, "I loved ___ because ___", and BookBot answers with three
books seen from three angles: a popular pick, a deeper literary pick, and one whose main
character mirrors the one you loved. Each comes with a short explanation of why it matches
and, when Open Library knows it, its cover and metadata; otherwise the card says it is not
verified.

**Live demo:** <https://recommendation-livre.vercel.app>. Nothing to install. An
answer usually takes 5 to 15 seconds.

**Which model answers?** The public demo runs on Gemini 3.5 Flash. The code can fall back to
OpenAI when a key is set; the demo has none. Each answer names its model, and
[`/health`](https://bookbot-api.vercel.app/health) lists the engines available.

![BookBot on arrival: a filled-in loan card, the model's answer beside it, and a shelf where the three recommended books face out](docs/screenshot.webp)

<sub>Real output of Gemini 3.5 Flash (23 December 2026) for "I loved *The Night Circus* because it
felt like walking through a dream, and the romance took its time". Covers, authors, years and descriptions
come from Open Library; the reply, the hooks and the match explanations are written by the
model. This is the saved answer the page opens on.</sub>

## How it works

```mermaid
flowchart LR
    U([Reader]) -->|title + feeling| FE["React app<br/>Vercel"]
    FE -->|POST /chatbot/| API["FastAPI<br/>Vercel function"]
    API -->|"① search the source title"| OL1[("Open Library")]
    API -->|"② prompt + source record, JSON output"| LLM{{"Gemini 3.5 Flash<br/>fallback: OpenAI gpt-4o-mini"}}
    LLM --> N["③ check<br/>drop the source book and duplicates"]
    N -.->|"empty slot: ask once more"| LLM
    N -->|"④ three lookups in parallel"| OL2[("Open Library<br/>covers, metadata")]
    OL2 -->|reply + 3 books + insights| FE
```

1. **Source record.** The backend looks up the book the reader named on Open Library and gives
   the model its title, author, year and useful subjects (shelf marks and tags such as
   `nyt:...` are filtered out). Records are grouped by author and ranked by readers; if no
   author clearly dominates, nothing is sent, because the wrong namesake misleads the model
   more than no record. This describes the source book only: it does not check the
   recommendations, which happens in step 4.
2. **Structured generation.** The model must answer in JSON (`response_mime_type` for Gemini,
   `json_object` for OpenAI) following a fixed schema: a short reply, one book per category
   (`popular`, `deep`, `character`) and, for each, a hook, why it matches, a reading mood and a
   confidence score. *Quick* and *Deep* use the same Gemini model; *Deep* lets it reason
   longer and asks for a four-axis analysis (themes, style, character arc, emotional impact).
3. **Checks in code.** The source book is removed in all its forms (editions, "1984
   (adaptation)", study guides), and so are duplicates. If a slot is empty, the model is asked
   once more for that slot; if it fails again, the slot stays empty. Nothing is filled in on
   the model's behalf: no default score, no stock sentence.
4. **Verification and enrichment.** The three picks are looked up on Open Library in parallel, by title and by
   the author the model gave, for the cover, author, first publication year and description.
   Open Library's first year is the earliest date typed on any edition, sometimes a wrong one,
   so the model's year is used to correct it.
   Among exact title matches, the record with a cover and the most editions wins, so a
   graphic novel or a study guide does not stand in for the book itself. If a lookup fails or
   only finds books by other authors, the card shows the model's metadata, without a cover,
   marked "Not verified on Open Library".

Other choices worth noting:

- **The interface is a loan card and a shelf.** Each book arrives spine out, bound in the main
  colour of its real cover (read in the browser from the Open Library image), then turns to its
  cover. The three reasons sit side by side under the shelf.
- **There is something to read before typing.** The page opens on a saved card and the answer the
  model gave it, with its date. Tabs switch between three saved cards and a blank one; the shelf
  holds the books of all three.
- **Honest waiting and failing.** While the model works, the page lists what the API does without
  pretending to track it. If the API is down or out of quota, the saved answers still open
  (`frontend/src/data/recorded.json`, made by `scripts/record-examples.mjs`; four publication
  years were corrected by hand afterwards).
- **Provider fallback.** Gemini is tried first; if it is unavailable (missing key, quota,
  timeout) the request goes to OpenAI, if a key is set. The answer names the model that wrote
  it, and a model menu appears only when the API has more than one engine.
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

## Does the feeling really matter?

Measured on 22 December 2026 with `gemini-3.5-flash` in *Quick* mode, the
model of the public demo: 50 well-known books, two opposite feelings each,
every request sent twice, plus one request per book without any feeling. That is 250 answers
and 750 recommended books.

| Share of books two lists have in common | Mean | 95 % interval |
|---|---|---|
| Same book, same feeling, two draws (noise floor) | 56 % | 51–61 % |
| Same book, **opposite feelings** | **7 %** | 4–10 % |
| Same book, with a feeling vs without | 22 % | 18–26 % |

**The feeling does change the recommendations**, far beyond the model's own randomness: opposite
feelings about the same book lead to almost entirely different lists.

- **Do the books exist?** Open Library finds 96 % of the picks by title and author. The 13
  distinct books it misses (out of 368) look real on a manual read; they include translations
  filed under their original title, such as *The House of the Spirits*.
- **Always the same famous titles?** No: in 50 lists, the ten most frequent books take 15–16 %
  of the places, with or without a feeling. The model-free baseline, the most-read Open Library
  books on the source's first subject, repeats itself more (about a third of the places, 41
  books with a usable subject) and shares almost nothing with the model's lists (0.4 %).

What this does not show: that the books are *good* matches. No reader judged them. The feelings
were written for the test, by an AI assistant, and are more clear-cut than what visitors type;
the 50 books are famous ones, mostly in English. The subject baseline is crude (for *1984*, it
returns other Orwell editions).

Inputs, all lists and metrics are in [`backend/evaluation`](backend/evaluation). From `backend/`,
`python -m evaluation.run --recompute` recalculates the figures from the saved lists without any
network call.

## API

| Method | Path | Body | Returns |
|---|---|---|---|
| `GET` | `/health` | — | `{"status", "providers": {"gemini": bool, "openai": bool}, "models": {provider: name}, "client_ip_from"}` (keys never exposed) |
| `POST` | `/chatbot/` | `{"title", "feeling", "mode": "flash"\|"deep", "provider": "auto"\|"gemini"\|"openai"}` | `{"reply", "books": {popular, deep, character}, "insights": {...}, "model"}`; each book has `verified`, an empty slot is `null` |
| `POST` | `/chatbot/from-image` | `{"image_base64", "mime_type", "feeling", "mode", "provider"}` | same as above plus `detected_title` |

Errors: `400` invalid image payload, `422` invalid input or unreadable cover, `429` too many requests, `502` the model returned invalid JSON or no usable book,
`503` no LLM provider available.

## Run it locally

Requirements: Python 3.10+, Node 18+ (CI uses 22), and a Gemini or OpenAI API key.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # set VERTEX_API_KEY, GEMINI_API_KEY or OPENAI_API_KEY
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
| `VERTEX_API_KEY` | — | Gemini through Vertex AI (express-mode key), tried first |
| `GEMINI_API_KEY` | — | Gemini through Google AI Studio, used when there is no Vertex key |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Gemini model, for both modes |
| `OPENAI_API_KEY` | — | OpenAI key (optional fallback) |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model |
| `DEFAULT_LLM_PROVIDER` | `auto` | provider used when the request does not specify one |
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
npm run lint && npm test && npm run build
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
  services/gpt.py          prompts, Gemini/OpenAI calls, checks and second request
  services/titles.py       title comparison (editions, adaptations, study guides)
  services/openlibrary.py  Open Library source record, search and work details
  services/rate_limit.py   in-memory sliding-window limiter
  api/index.py             the same API as a Vercel Python function
  evaluation/              50-book evaluation: script, inputs and saved results
  tests/                   pytest suite
frontend/
  src/App.jsx              the page: card, waiting, errors, results
  src/components/          LoanCard (the sentence), DateStamp, Shelf (spines, covers, reasons)
  src/lib/                 API client, card edits, call numbers, cover colours
  src/data/                example sentences, their saved answers and cover colours
  tests/                   unit tests (node --test)
```

## Limitations

- Recommendations come from a language model. Open Library tells whether a book exists, not
  whether it is a good match.
- "Not verified" does not mean invented: some translated books are only filed under their
  original title and are not found by their English one.
- Years come from Open Library's record, checked against the model's, and can still be wrong,
  especially for translations filed under their original title.
- The `confidence` in the API's answer is the model's own estimate, not a measured accuracy; the
  interface does not show it.
- The rate limits, including the daily cap, live in process memory: they reset on restart and
  each instance counts its own requests, so the real ceiling is the cap times the number of
  instances. A hard spending limit has to be set with the LLM provider.
- No accounts or history: each search is independent. The product roadmap (in French) is in
  [`PLAN.md`](PLAN.md).

## License

[MIT](LICENSE)
