# BookBot — AI Book Recommendation Chatbot

## Tagline
Chat-based AI that recommends books based on your emotional response to your last read.

## Description
A conversational book recommendation engine where you share the title of a book you loved and how it made you feel, then receive 3 curated suggestions: one popular pick, one deep cut, and one character-driven gem. Powered by OpenAI with metadata enrichment from the Open Library API. Deployed with React on Vercel and FastAPI on Render.

## Motivation
Generic genre-based recommendations miss what makes a book resonate. This approach matches emotional and thematic dimensions — not just categories.

## Tech Stack
- **Frontend**: React 19, Vite 6, Axios, Lucide React
- **Backend**: Python 3, FastAPI, Google Gemini, OpenAI
- **APIs**: Open Library API (covers, metadata)
- **DevOps**: Vercel (frontend), Vercel Python function (backend)

## Key Features
- 2-step conversational flow: title → feeling → 3 personalized recommendations
- Structured JSON output from Gemini 3.5 Flash (OpenAI gpt-4o-mini as fallback), normalised in code
- Open Library API for real cover images and author metadata
- CORS-configured FastAPI with async LLM calls, per-client rate limiting
- Fully deployed and accessible online

## Skills Demonstrated
- Full-stack development (React + FastAPI)
- LLM prompt engineering for structured output
- Third-party API integration
- Cloud deployment (Vercel)
- Conversational UI/UX design

## Category
`Web App` · `AI` · `Full-Stack`

## Status
Complete

## Complexity
⭐⭐⭐ Intermediate

## Links
- GitHub: https://github.com/yanimohellebi26/recommendation-livre
- Demo: https://recommendation-livre.vercel.app
