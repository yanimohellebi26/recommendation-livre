# BookBot frontend

React 19 + Vite 6 single-page app: a loan card to fill in ("I loved ___ because ___") and
a library shelf where the three books arrive. See the [root README](../README.md) for the full project.

```bash
npm ci
npm run dev      # http://localhost:5173, calls http://127.0.0.1:8000 by default
npm run lint
npm test
npm run build
```

Environment (`.env.local`, see `.env.example`):

- `VITE_API_URL`: backend URL (defaults to `http://127.0.0.1:8000` in development and to the
  `bookbot-api` Vercel function in production builds).
- `VITE_DEFAULT_PROVIDER`: engine selected by default (`gemini`, `auto` or `openai`).
